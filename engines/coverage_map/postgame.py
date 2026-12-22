"""The map after the final whistle: what the offense did to the defense, zone by zone, with play charting and Next Gen Stats.

For every finished game and both defenses:
- what the map expected, using only earlier weeks, and what then happened;
- how the pre-game breakout and edge picks did;
- findings that the play-by-play text does not show: open receivers who were not paid off, catchable balls that hit the ground,
  what blitz, play action and motion were worth, how many defenders were in the box and what the runner did against it.

    python -m engines.coverage_map.postgame --season 2026 --work /tmp/coverage_map_work

Writes data/historical/coverage_map/<season>.json (one record per game and defense) and refreshes the recall notes. Findings are
descriptive and carry no weight in any projection; carryforward.py tests whether they repeat.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import model as M
from .carryforward import plain

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / "data/historical/coverage_map"
NOTES = ROOT / "research/learning_memory/research_intake/coverage_map_recent_games.json"
VERDICTS = Path(__file__).with_name("carryforward.json")
EXTRA = ["play_id", "epa", "qb_dropback", "passer_player_id", "passer_player_name", "yards_gained", "first_down", "qtr", "home_team",
         "away_team", "home_score", "away_score", "qb_kneel", "qb_spike"]
FTN = ["nflverse_game_id", "nflverse_play_id", "n_blitzers", "n_defense_box", "is_motion", "is_play_action", "is_catchable_ball",
       "is_contested_ball", "is_drop", "is_throw_away"]
MIN_WEEK_EXPECT = 4       # before this the defense has too few games to expect anything of
MIN_SPLIT = 8             # plays on each side of a split before it is worth a sentence
OPEN_PCT = 0.75           # separation above this share of the position's games counts as open


def load(work: Path, season: int) -> dict:
    pbp = pd.read_parquet(work / "pbp.parquet", columns=sorted(set(M.PBP_COLS + EXTRA)))
    ftn = pd.read_parquet(work / "ftn.parquet", columns=FTN)
    pbp = pbp.merge(ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"}), how="left", on=["game_id", "play_id"])
    ngs = {k: pd.read_parquet(work / f"ngs_{k}.parquet") for k in ("receiving", "passing", "rushing")}
    ngs = {k: d[(d.season == season) & (d.week > 0) & (d.season_type == "REG")] for k, d in ngs.items()}
    return {"pbp": pbp[pbp.season_type == "REG"], "ngs": ngs, "pfr": pd.read_parquet(work / "pfr.parquet"),
            "roster": pd.read_parquet(work / "roster.parquet").dropna(subset=["gsis_id"]).sort_values("week"),
            "snaps": pd.read_parquet(work / "snaps.parquet")}


def _num(x, d=1):
    return None if x is None or pd.isna(x) else round(float(x), d)


def words(z: str) -> str:
    d, s = z.split("_")
    return f"{'behind the line' if d == 'behind' else d} {s}"


def split(g: pd.DataFrame, on: pd.Series) -> dict | None:
    """EPA a dropback with something and without it, when both sides have enough plays."""
    a, b = g[on.fillna(False).astype(bool)], g[~on.fillna(False).astype(bool)]
    if min(len(a), len(b)) < MIN_SPLIT:
        return None
    return {"n": [len(a), len(b)], "epa": [_num(a.epa.mean(), 2), _num(b.epa.mean(), 2)], "gap": _num(a.epa.mean() - b.epa.mean(), 2)}


def findings(d: str, o: str, zones: dict, rec: list, dfs: list, splits: dict, qb: dict | None, rb: list, box: dict | None) -> list[dict]:
    F = []
    add = lambda kind, text, n, **k: F.append({"kind": kind, "text": text, "n": n, **k})
    for z, v in zones.items():
        if v["exp"] is not None and v["tgt"] >= 3 and v["yds"] - v["exp"] >= 25:
            add("zone_leak", f"{d} leaked {words(z)}: {v['yds']} yards on {v['tgt']} targets, where {v['exp']:.0f} was normal for them.",
                v["tgt"], zone=z, size=round(v["yds"] - v["exp"], 1), seen_in="play-by-play")
    for r in rec:
        if r["open"] and r["tgt"] >= 4 and r["base"] is not None and r["yds"] < r["base"]:
            add("open_not_paid", f"{r['name']} got open but was not paid: {r['sep']} yards of separation on {r['tgt']} targets, only {r['yds']} "
                f"yards against a {r['base']:.0f} average.", r["tgt"], player=r["name"], pid=r["pid"], size=round(r["base"] - r["yds"], 1), seen_in="Next Gen Stats")
        if r["left"] >= 25:
            add("left_on_field", f"{r['left']} air yards of catchable balls to {r['name']} hit the ground"
                + (f", with {r['drops']} drop{'s' if r['drops'] != 1 else ''}." if r["drops"] else "."), r["tgt"], player=r["name"],
                pid=r["pid"], size=r["left"], seen_in="FTN charting")
    for p in dfs[:2]:
        if p["tgt"] >= 5 and p["yds"] >= 50:
            add("defender_attacked", f"{o} went at {p['name']}: {p['rec']} of {p['tgt']} for {p['yds']} yards{', ' + str(p['td']) + ' TD' if p['td'] else ''}.",
                p["tgt"], player=p["name"], size=p["yds"], seen_in="PFR charting")
    say = {"blitz": ("when {d} blitzed", "when they did not"), "play_action": ("on {o} play action", "on other dropbacks"),
           "motion": ("with {o} motion before the snap", "without it")}
    for k, s in splits.items():
        if s and abs(s["gap"]) >= 0.35:
            x, y = (t.format(d=d, o=o) for t in say[k])
            add(k, f"{s['epa'][0]:+.2f} points a dropback for {o} {x} ({s['n'][0]} plays), {s['epa'][1]:+.2f} {y} ({s['n'][1]}).", sum(s["n"]),
                size=s["gap"], seen_in="FTN charting")
    if qb and qb["cpoe"] is not None and abs(qb["cpoe"]) >= 8 and qb["att"] >= 15:
        add("qb_accuracy", f"{qb['name']} completed {abs(qb['cpoe']):.0f} points {'more' if qb['cpoe'] > 0 else 'fewer'} than the throws called for, "
            f"holding the ball {qb['ttt']} seconds.", qb["att"], size=qb["cpoe"], seen_in="Next Gen Stats")
    for r in rb:
        if r["ryoe"] is not None and abs(r["ryoe"]) >= 20:
            add("run_over_expected", f"{r['name']} ran for {r['yds']} yards, {abs(r['ryoe']):.0f} {'more' if r['ryoe'] > 0 else 'fewer'} than the blocking "
                f"and defenders allowed for. {r['box8']:.0f}% of the runs faced eight or more in the box.", r["att"], player=r["name"], size=r["ryoe"],
                seen_in="Next Gen Stats")
    if box and abs(box["gap"]) >= 2.5:
        add("box", f"{o} gained {box['light']} yards a carry against six or fewer in the box ({box['n'][0]} runs) and {box['heavy']} against more ({box['n'][1]}).",
            sum(box["n"]), size=box["gap"], seen_in="FTN charting")
    return F


def side(o: str, d: str, gid: str, week: int, S: dict, prior: dict | None) -> dict:
    q = S["by"]["q"].get((gid, d), S["q"].iloc[:0])
    lg, plg = S["lg_zone"], None if prior is None else prior["lg"]
    zones = {}
    for z in M.ZONES:
        x = q[q.zone == z]
        exp = None if prior is None else float(prior["dz_all"].loc[(d, z), "yds_pg"] * prior["g"][d] + plg[z] * M.PRIOR_GAMES) / (prior["g"][d] + M.PRIOR_GAMES)
        zones[z] = {"tgt": int(len(x)), "rec": int(x.complete_pass.sum()), "yds": int(x.yds.sum()), "exp": _num(exp),
                    "epa": _num(x.epa.sum()), "heat": round(float((x.yds.sum() + S["floor"]) / (lg[z] + S["floor"])), 2)}
    ng = S["ngs"]["receiving"]
    ng = ng[(ng.week == week) & (ng.team_abbr == S["ngs_team"].get(o, o))].set_index("player_gsis_id")
    rec = []
    for pid, x in q.groupby("receiver_player_id"):
        pos = S["pos"].get(pid)
        base = None if prior is None or pid not in prior["rec"].index else float((prior["rec"].yds5[pid] + prior["rec"].yds[pid]) / 2)
        n = ng.loc[pid] if pid in ng.index else None
        miss = x[(x.complete_pass != 1) & (x.is_catchable_ball == True)]  # noqa: E712
        cut = S["sep_cut"].get(M.position_group(pos or ""), 99)
        rec.append({"pid": pid, "name": S["name"].get(pid, pid), "pos": pos, "tgt": int(len(x)), "rec": int(x.complete_pass.sum()), "yds": int(x.yds.sum()),
                    "td": int(x.td.sum()), "base": _num(base), "sep": None if n is None else _num(n.avg_separation), "cush": None if n is None else _num(n.avg_cushion),
                    "yacoe": None if n is None else _num(n.avg_yac_above_expectation), "open": bool(n is not None and n.avg_separation >= cut),
                    "left": int(miss.air_yards.clip(lower=0).sum()), "drops": int((x.is_drop == True).sum()),  # noqa: E712
                    "zone": x.zone.value_counts().index[0]})
    rec.sort(key=lambda r: -r["yds"])
    pfr = S["by"]["pfr"].get((gid, d), S["pfr"].iloc[:0])
    pf = pfr[pfr.def_targets > 0].sort_values("def_yards_allowed", ascending=False)
    dfs = [{"name": r.pfr_player_name, "tgt": int(r.def_targets), "rec": int(r.def_completions_allowed), "yds": int(np.nan_to_num(r.def_yards_allowed)),
            "td": int(np.nan_to_num(r.def_receiving_td_allowed))} for r in pf.itertuples()]
    p = S["by"]["pbp"][(gid, d)]
    db = p[(p.qb_dropback == 1) & p.epa.notna() & p.n_blitzers.notna()]
    splits = {"blitz": split(db, db.n_blitzers > 0), "play_action": split(db, db.is_play_action), "motion": split(db, db.is_motion)} if len(db) else {}
    ps = S["ngs"]["passing"]
    ps = ps[(ps.week == week) & (ps.team_abbr == S["ngs_team"].get(o, o))].sort_values("attempts", ascending=False)
    qb = None if ps.empty else {"name": ps.iloc[0].player_display_name, "att": int(ps.iloc[0].attempts), "ttt": _num(ps.iloc[0].avg_time_to_throw, 2),
                                "cpoe": _num(ps.iloc[0].completion_percentage_above_expectation), "aggr": _num(ps.iloc[0].aggressiveness)}
    ru = S["ngs"]["rushing"]
    ru = ru[(ru.week == week) & (ru.team_abbr == S["ngs_team"].get(o, o))]
    rb = [{"name": r.player_display_name, "att": int(r.rush_attempts), "yds": int(r.rush_yards), "ryoe": _num(r.rush_yards_over_expected),
           "box8": _num(r.percent_attempts_gte_eight_defenders)} for r in ru.itertuples()]
    run = p[(p.rush_attempt == 1) & (p.qb_dropback != 1) & (p.qb_kneel != 1) & p.n_defense_box.notna() & (p.n_defense_box > 0)]
    lo, hi = run[run.n_defense_box <= 6], run[run.n_defense_box > 6]
    box = None if min(len(lo), len(hi)) < MIN_SPLIT else {"light": _num(lo.yards_gained.mean()), "heavy": _num(hi.yards_gained.mean()),
                                                           "n": [len(lo), len(hi)], "gap": _num(lo.yards_gained.mean() - hi.yards_gained.mean())}
    picks, snaps = {}, (gid, o) in S["by"]["snaps"]
    if prior is not None and snaps:      # snap counts can post hours after the plays; without them there is no active list to pick from
        # everyone who took a snap that day (the active list a map drawn after inactives would have), targeted or not
        sn = S["by"]["snaps"].get((gid, o), S["snaps"].iloc[:0])
        sn = sn[sn.offense_snaps > 0].pfr_player_id.map(S["pfr_to_gsis"])
        r = prior["rec"].loc[prior["rec"].index.intersection(sn.dropna())]
        s = M.score(r, prior["dz"], prior["dp"], d)
        e, b = M.picks(s)
        act = {x["pid"]: x["yds"] for x in rec}
        for k, pid in (("breakout", b), ("edge", e)):
            if pid is not None:
                y, base = act.get(pid, 0), float(s.base[pid])
                picks[k] = {"pid": pid, "name": S["name"].get(pid, pid), "base": _num(base), "yds": y, "mult": round(float(s.mult[pid]), 2),
                            "beat": bool(y > base), "big": bool(y >= 1.5 * base and y >= base + 20)}
    h = p.iloc[0]
    return {"game_id": gid, "week": week, "def": d, "off": o, "score": f"{h.away_team} {int(h.away_score)}, {h.home_team} {int(h.home_score)}",
            "zones": zones, "rec": [r for r in rec if r["tgt"] >= 1], "dfs": dfs, "splits": splits, "qb": qb, "rb": rb, "box": box, "picks": picks,
            "charted": bool(len(db)), "ngs": bool(len(ng)), "pfr": bool(len(dfs)), "snaps": snaps,
            "findings": findings(d, o, zones, rec, dfs, splits, qb, rb, box)}


def prepare(data: dict, pfr_to_gsis: dict) -> dict:
    ro = data["roster"]
    S = {"pfr_to_gsis": pfr_to_gsis, "pos": dict(zip(ro.gsis_id, ro.position)), "name": dict(zip(ro.gsis_id, ro.full_name)), **data}
    S["q"] = M.targets(data["pbp"], S["pos"])
    teams = set(data["pbp"].defteam.dropna())
    S["ngs_team"] = {"LA": "LAR"} if "LAR" in set(data["ngs"]["receiving"].team_abbr) and "LA" in teams else {}
    r = data["ngs"]["receiving"]
    S["sep_cut"] = r.groupby(r.player_position.map(M.position_group)).avg_separation.quantile(OPEN_PCT).to_dict()
    S["by"] = {k: dict(tuple(S[k].groupby(["game_id", t]))) for k, t in (("q", "defteam"), ("pbp", "defteam"), ("pfr", "team"), ("snaps", "team"))}
    n = data["pbp"].groupby("defteam").game_id.nunique().sum()
    S["by_games"] = n
    S["lg_zone"] = (S["q"].groupby("zone").yds.sum() / n).reindex(M.ZONES, fill_value=0.0)
    S["floor"] = 0.4 * S["lg_zone"].mean() * 2          # one game is noisier than a season, so twice the season map's floor
    S["osnaps"] = M.offense_snaps(data["snaps"], pfr_to_gsis)
    return S


def prior_to(S: dict, week: int) -> dict | None:
    """Everything the map knew going into a week, kept once built."""
    if week < MIN_WEEK_EXPECT:
        return None
    if week not in S.setdefault("prior", {}):
        S["prior"][week] = _prior(S, week)
    return S["prior"][week]


def _prior(S: dict, week: int) -> dict:
    q, g = S["q"][S["q"].week < week], M.games_played(S["pbp"][S["pbp"].week < week])
    dz = M.defense_zones(q, g)
    return {"g": g, "lg": (q.groupby("zone").yds.sum() / g.sum()).reindex(M.ZONES, fill_value=0.0), "dz": dz, "dz_all": dz[dz.p == "ALL"].set_index(["defteam", "zone"]), "dp": M.defense_positions(q, g),
            "rec": M.receivers(q, S["osnaps"][S["osnaps"].week < week])}


_JOB = None


def _one(x):
    return _JOB(x)


def spread(job, items: list) -> list:
    """job(item) for every item, one process a core. Weeks do not depend on each other, and a fork shares the loaded season."""
    global _JOB
    _JOB = job
    if len(items) < 3 or "fork" not in mp.get_all_start_methods():
        return [job(i) for i in items]
    with mp.get_context("fork").Pool(min(4, mp.cpu_count(), len(items))) as pool:
        return pool.map(_one, items, chunksize=1)


def review(S: dict, weeks=None) -> list[dict]:
    p = S["pbp"]
    done = p[p.home_score.notna()].groupby(["week", "game_id"]).agg(a=("away_team", "first"), h=("home_team", "first")).reset_index()

    def week(w: int) -> list[dict]:
        prior = prior_to(S, w)
        return [side(o, d, r.game_id, w, S, prior) for r in done[done.week == w].itertuples() for o, d in ((r.a, r.h), (r.h, r.a))]

    return [x for G in spread(week, [int(w) for w in sorted(done.week.unique()) if not weeks or int(w) in weeks]) for x in G]


def save(season: int, records: list[dict], now: str, store: Path = STORE) -> Path:
    store.mkdir(parents=True, exist_ok=True)
    f = store / f"{season}.json"
    records = json.loads(json.dumps(records, allow_nan=False))
    if f.exists() and json.loads(f.read_text())["records"] == records:
        return f
    head = {"schema": "coverage-map-postgame/1", "season": season, "built_utc": now, "weight": 0}
    f.write_text(json.dumps(head)[:-1] + ', "records": [\n' + ",\n".join(json.dumps(r, separators=(",", ":"), allow_nan=False) for r in records) + "\n]}\n")
    return f


def recent(records: list[dict], team: str, n: int = 3) -> dict:
    """What the last n maps of this defense had in common: zones that leaked more than once, and the loudest charted findings."""
    R = sorted((r for r in records if r["def"] == team), key=lambda r: r["week"])[-n:]
    leaks = pd.Series([f["zone"] for r in R for f in r["findings"] if f["kind"] == "zone_leak"], dtype=object).value_counts()
    return {"weeks": [r["week"] for r in R], "leaks": {k: int(v) for k, v in leaks.items()},
            "findings": [{"week": r["week"], "off": r["off"], **f} for r in reversed(R) for f in r["findings"]]}


def write_notes(records: list[dict], verdict: str, now: str) -> int:
    """One recall note per defense, plus the test verdicts, in the shape the pregame recall already reads."""
    notes = []
    for t in sorted({r["def"] for r in records}):
        x = recent(records, t)
        last = x["weeks"][-1]
        rep = [f"{words(k)} ({v} of {len(x['weeks'])})" for k, v in x["leaks"].items() if v > 1]
        top = [f"wk{f['week']} vs {f['off']}: {f['text']}" for f in x["findings"] if f["kind"] != "zone_leak"][:4]
        notes.append({"id": f"cov-map-{t.lower()}-wk{last:02d}", "lesson_id": f"CM-{t}-wk{last:02d}", "teams": [t], "status": "research_only",
                      "claim": f"Coverage map of the {t} defense, weeks {', '.join(map(str, x['weeks']))}: "
                               + (f"leaked more than once {', '.join(rep)}." if rep else "no zone leaked more than once."),
                      "verified_finding": " ".join(top) or "No charted finding cleared the bar.",
                      "caveats": f"Descriptive, weight 0. {verdict}",
                      "available_at": now, "observed_at": now, "evidence_class": "descriptive_postgame_map"})
    doc = {"schema_version": "research_intake_reconciled_v1", "title": "Coverage map: what each defense gave up lately", "created_at_utc": now,
           "source_cutoff_utc": now, "forecast_status": "research_only", "numerical_weight": 0, "notes": notes}
    # an unchanged note keeps the time it first became available, and an unchanged file is not rewritten, so recall is not re-fed old news
    old = json.loads(NOTES.read_text()) if NOTES.exists() else {"notes": []}
    bare = lambda n: {k: v for k, v in n.items() if k not in ("available_at", "observed_at")}
    was = {n["id"]: n for n in old["notes"]}
    doc["notes"] = [was[n["id"]] if n["id"] in was and bare(was[n["id"]]) == bare(n) else n for n in notes]
    if doc["notes"] != old["notes"]:
        NOTES.write_text(json.dumps(doc, indent=1) + "\n")
    return len(notes)


def main():
    from .build import fetch, id_map
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--work", type=Path, default=Path("/tmp/coverage_map_work"))
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--records-only", type=Path, help="write the records to this folder and leave the recall notes alone (past seasons)")
    a = ap.parse_args()
    if not a.no_fetch:
        fetch(a.work, a.season, sharp=False)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    S = prepare(load(a.work, a.season), id_map())
    R = review(S)
    f = save(a.season, R, now, a.records_only or STORE)
    if a.records_only:
        return print(f"{f}: {len(R)} maps")
    n = write_notes(R, plain(VERDICTS), now)
    P = [r["picks"] for r in R]
    for k in ("breakout", "edge"):
        x = [p[k] for p in P if k in p]
        print(f"{k}: {len(x)} picks, beat own average {sum(i['beat'] for i in x)}, big game {sum(i['big'] for i in x)}")
    print(f"{f}: {len(R)} maps, {sum(len(r['findings']) for r in R)} findings, {n} recall notes")


if __name__ == "__main__":
    main()
