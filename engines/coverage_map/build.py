"""Build the defensive zone coverage map page.

    python -m engines.coverage_map.build --week 16 --also 2026_15_NE_KC --plug runs/coverage_map/plug.json \
        --out runs/coverage_map/index.html

Pulls fresh public data into --work (nflverse play-by-play, rosters, depth charts, injuries, PFR coverage charting and
schedule; Sharp Football's free team tables), then writes one self-contained page. Pass --no-fetch to reuse --work.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from pregame.coverage_rates import NAME2AB, UA, _Table

from pregame.sources import espn_injuries

from . import brief as B
from . import defenders as DE
from . import finished as F
from . import layers as Y
from . import mismatch as MM
from . import model as M
from . import plug as P
from . import postgame as PG
from . import roles as RO

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download"
SHARP = "https://www.sharpfootballanalysis.com/stats-nfl/{}/"
SHARP_PAGES = {"scheme": "nfl-coverage-schemes", "pos": "nfl-coverage-stats-by-position", "front": "nfl-defensive-tendencies"}
OUT_STATUS = {"Out", "Doubtful"}
NAMES = {v: k for k, v in NAME2AB.items()}


def files(season: int) -> dict:
    return {"pbp": f"pbp/play_by_play_{season}.parquet", "roster": f"weekly_rosters/roster_weekly_{season}.parquet",
            "depth": f"depth_charts/depth_charts_{season}.parquet", "inj": f"injuries/injuries_{season}.parquet",
            "snaps": f"snap_counts/snap_counts_{season}.parquet",
            "pfr": f"pfr_advstats/advstats_week_def_{season}.parquet", "ftn": f"ftn_charting/ftn_charting_{season}.parquet",
            **{f"ngs_{k}": f"nextgen_stats/ngs_{k}.parquet" for k in ("receiving", "passing", "rushing")}}


def _get(url: str, dest: Path) -> None:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        dest.write_bytes(r.read())


def fetch(work: Path, season: int, sharp: bool = True) -> None:
    work.mkdir(parents=True, exist_ok=True)
    for k, p in files(season).items():
        _get(f"{NFLVERSE}/{p}", work / f"{k}.parquet")
    _get(f"{NFLVERSE}/schedules/games.csv", work / "games.csv")
    (work / "pulled_utc.txt").write_text(datetime.now(timezone.utc).isoformat(timespec="minutes"))
    if not sharp:
        return
    for k, p in Y.extra_files(season).items():
        try:
            _get(f"{NFLVERSE}/{p}", work / f"{k}.parquet")
        except OSError as e:                                      # the current season's route file is usually not posted
            (work / f"{k}.parquet").unlink(missing_ok=True)
            print(f"coverage map: {p} not available ({e})")
    (work / "espn.json").write_text(json.dumps(espn_injuries()))      # never raises; its own status says when ESPN is down
    for k, p in SHARP_PAGES.items():
        _get(SHARP.format(p), work / f"sharp_{k}.html")
    subprocess.run([sys.executable, str(ROOT / "tools/refresh_sharp_public_2026.py"), "--out", str(work / "personnel.json")],
                   check=True, stdout=subprocess.DEVNULL)


def sharp_table(work: Path, key: str) -> tuple[pd.DataFrame, str | None]:
    html = (work / f"sharp_{key}.html").read_text(errors="ignore")
    t = _Table()
    t.feed(html)
    rows = [r for r in t.rows if r and r[0] in NAME2AB]
    if len(rows) != 32:
        raise ValueError(f"Sharp table {key}: expected 32 teams, got {len(rows)}")
    d = pd.DataFrame([r[1:] for r in rows], columns=[h.lower() for h in t.head[1:len(rows[0])]], index=[NAME2AB[r[0]] for r in rows])
    d = d.apply(lambda c: pd.to_numeric(c.str.replace("%", ""), errors="coerce"))
    m = re.search(r"Updated:\s*([A-Z][a-z]+ \d{1,2})", html)
    return d, (m.group(1) if m else None)


def last_name(full: str) -> str:
    parts = [p for p in full.split() if p.rstrip(".") not in ("Jr", "Sr", "II", "III", "IV", "V")]
    return " ".join(parts[1:]) or full


def label(players: list[dict]) -> None:
    """Last name only, with the initial (or first name) added where two players on the same side share it."""
    last = [last_name(p["name"]) for p in players]
    for p, l in zip(players, last):
        twins = [q["name"] for q, k in zip(players, last) if k == l]
        same_initial = sum(n[0] == p["name"][0] for n in twins) > 1
        p["short"] = l if len(twins) == 1 else f"{p['name'].split()[0]} {l}" if same_initial else f"{p['name'][0]}. {l}"


def depth_now(work: Path, roster: pd.DataFrame, inj: pd.DataFrame, back: set = frozenset()) -> pd.DataFrame:
    """Latest depth chart without anyone off the active roster or ruled out / doubtful on the latest report."""
    d = pd.read_parquet(work / "depth.parquet")
    d = d[d.dt == d.groupby("team").dt.transform("max")]
    active = set(roster[roster.status.isin(["ACT", "INA"])].gsis_id)
    out = set(inj[inj.report_status.isin(OUT_STATUS)].gsis_id)
    d = d[d.gsis_id.isin((active - out) | back)]
    return d.sort_values(["team", "pos_grp", "pos_abb", "pos_rank"])


def live_status(espn: dict, roster: pd.DataFrame, last_game: dict) -> tuple[set, set]:
    """(out, cleared) player ids from ESPN's live list, which moves days before the official report does.

    Out covers out, doubtful and injured reserve, but not a healthy scratch, whose tag is left over from the last game. Cleared is a player
    ESPN has listed without a designation since his team last played, so last week's report no longer keeps him off the map."""
    ids = {(t, P.norm(n)): i for t, n, i in zip(roster.team, roster.full_name, roster.gsis_id)}
    out, cleared = set(), set()
    for t, rows in (espn.get("teams") or {}).items():
        for r in rows:
            i = ids.get((t, P.norm(r["player"] or "")))
            if i is None or "coach's decision" in (r.get("comment") or ""):
                continue
            if r["status"] in (*OUT_STATUS, "Injured Reserve"):
                out.add(i)
            elif r["status"] == "Active" and str(r.get("date") or "")[:10] > last_game.get(t, "9999"):
                cleared.add(i)
    return out, cleared - out


def last_starters(pbp: pd.DataFrame, names: dict) -> dict:
    """Who threw the most passes for each team in its last game."""
    p = pbp[(pbp.season_type == "REG") & (pbp.pass_attempt == 1) & pbp.passer_player_id.notna()]
    p = p[p.week == p.groupby("posteam").week.transform("max")]
    n = p.groupby(["posteam", "passer_player_id"]).size().sort_values().reset_index()
    return {t: names.get(i, i) for t, i in zip(n.posteam, n.passer_player_id)}


def qb_notes(team: str, qb: str, before: str | None, listed, espn: dict) -> list[str]:
    """Say when this week's quarterback is not last week's, or not the one on the schedule, with ESPN's latest line on him."""
    other = lambda n: isinstance(n, str) and P.norm(n) != P.norm(qb)
    why = ([f"{before} threw the most passes in their last game"] if other(before) else []) + ([f"the schedule file lists {listed}"] if other(listed) else [])
    if not why:
        return []
    row = next((r for r in (espn.get("teams") or {}).get(team, []) if P.norm(r["player"] or "") == P.norm(qb)), {})
    news = f" ESPN on {row['date'][:10]}: {row['comment'].strip()}" if row.get("comment") else ""
    return [f"The map has {qb} at quarterback for {team}, but {' and '.join(why)}.{news}"]


def id_map() -> dict:
    m = pd.read_csv(ROOT / "data/historical/nflverse/pfr_advstats/pfr_gsis_map.csv").dropna(subset=["pfr_id", "gsis_id"])
    return dict(zip(m.pfr_id, m.gsis_id))


def defender_stats(work: Path) -> pd.DataFrame:
    a = pd.read_parquet(work / "pfr.parquet")
    a = a[a.game_type == "REG"]
    a["gsis_id"] = a.pfr_player_id.map(id_map())
    s = a.groupby("gsis_id").agg(g=("week", "nunique"), tgt=("def_targets", "sum"), rec=("def_completions_allowed", "sum"),
                                 yds=("def_yards_allowed", "sum"), td=("def_receiving_td_allowed", "sum"))
    team = a.groupby("team").def_yards_allowed.sum()
    s["share"] = s.yds / a.groupby("gsis_id").team.last().map(team)
    return s


CIRCLE = {"LDE": "DE", "RDE": "DE", "LDT": "DT", "RDT": "DT", "NT": "DT", "WLB": "LB", "SLB": "LB", "MLB": "LB",
          "LILB": "LB", "RILB": "LB", "LCB": "CB", "RCB": "CB", "NB": "CB", "FS": "S", "SS": "S"}


def defense_side(team: str, depth: pd.DataFrame, jersey: dict, ds: pd.DataFrame, forced: dict, chart: pd.DataFrame | None = None, spare=()) -> dict:
    """The lineup, spot by spot. chart: the full chart the spots come from, when depth holds only who was available.
    spare: (id, name, position) of others who played, most snaps first, for a spot whose listed players all sat."""
    d = depth[(depth.team == team) & depth.pos_grp.str.contains("Base")]
    chart = d if chart is None else chart[(chart.team == team) & chart.pos_grp.str.contains("Base")]
    front = chart.pos_grp.iloc[0].replace("Base ", "").replace(" D", "")
    slots = list(chart.sort_values("pos_slot").pos_abb.unique())
    group = lambda p: "secondary" if p in ("CB", "S", "DB", "FS", "SS") else "front"
    bad = set(forced) - set(slots)
    if bad:
        raise P.PlugError(f"{team} defense has no spot {sorted(bad)}; use {slots}")
    players, used = {}, {i for i, _ in forced.values()}
    for slot in slots:
        listed = [(r.gsis_id, r.player_name) for r in d[d.pos_abb == slot].sort_values("pos_rank").itertuples() if r.gsis_id not in used]
        if slot not in forced and not listed:                   # everyone listed is out or used: next man at the same position
            listed = [(r.gsis_id, r.player_name) for r in d[d.pos_abb.map(CIRCLE) == CIRCLE[slot]].sort_values("pos_rank").itertuples()
                      if r.gsis_id not in used]
        if slot not in forced and not listed:                   # then whoever else played there
            free = [x for x in spare if x[0] not in used | set(d.gsis_id)] or [x for x in spare if x[0] not in used]
            listed = [x[:2] for x in sorted(free, key=lambda x: (x[2] != CIRCLE[slot], group(x[2]) != group(CIRCLE[slot])))]
        if slot not in forced and not listed:
            raise P.PlugError(f"{team} has nobody left for {slot}; name one under teams.{team}.defense")
        pid, name = forced.get(slot) or listed[0]
        used.add(pid)
        p = {"pid": pid, "name": name, "pos": CIRCLE[slot], "no": jersey.get(pid), "slot": slot}
        if pid in ds.index:
            s = ds.loc[pid]
            p |= {"g": int(s.g), "tgt": int(s.tgt), "rec": int(s.rec), "yds": int(s.yds), "td": int(s.td),
                  "ypg": round(s.yds / s.g, 1), "rpg": round(s.rec / s.g, 1), "share": round(float(s.share), 3)}
        players[slot] = p
    label(list(players.values()))
    return {"front": front, "players": players}


def stars(defenses: dict) -> float:
    """Three stars: the lineup's most yards allowed per game over their last seven, plus anyone in the league's top 10% of lineup defenders."""
    pool = [p["l7"]["ypg"] for d in defenses.values() for p in d["players"].values() if "rank" in p.get("l7", {})]
    cut = float(pd.Series(pool).quantile(0.9))
    for d in defenses.values():
        ok = [p for p in d["players"].values() if p.get("l7", {}).get("g", 0) >= DE.MIN_GAMES]
        top = max(ok, key=lambda p: p["l7"]["ypg"], default=None)
        for p in ok:
            p["star"] = bool(p is top or p["l7"]["ypg"] >= cut)
    return round(cut, 1)


def offense_side(team: str, depth: pd.DataFrame, jersey: dict, rec: pd.DataFrame, packages: dict, forced: dict) -> dict:
    d = depth[(depth.team == team) & depth.pos_grp.isin(["3WR 1TE"])]

    taken = {i for i, _ in forced.values()}

    def person(pid, name, pos):
        p = {"pid": pid, "name": name, "pos": pos, "no": jersey.get(pid)}
        if pid in rec.index:
            s = rec.loc[pid]
            side = lambda w: float(s[[z for z in M.ZONES if z.endswith(w)]].sum())
            p |= {"ypg": round(s.yds, 1), "rpg": round(s.rec, 1), "tpg": round(s.tgt, 1), "yds5": round(s.yds5, 1),
                  "rec5": round(s.rec5, 1), "tgt5": round(s.tgt5, 1), "snap2": None if pd.isna(s.snap2) else round(float(s.snap2), 2),
                  "left": side("left"), "right": side("right"), "adot": float(s.adot)}
        return p

    def top(pos, n):
        rows = d[(d.pos_abb == pos) & ~d.gsis_id.isin(taken)].sort_values("pos_rank").drop_duplicates("gsis_id").head(n)
        return [person(r.gsis_id, r.player_name, pos) for r in rows.itertuples()]

    wr, te, rb, qb, fb = top("WR", 3), top("TE", 3), top("RB", 2), top("QB", 1), top("FB", 1)
    if len(wr) == 3:                                    # slot = shortest average target; no public alignment data for 2026
        wr.sort(key=lambda p: p.get("adot", 99))
        slot, wide = wr[0], sorted(wr[1:], key=lambda p: p.get("left", 0) - p.get("right", 0), reverse=True)
        wr = [wide[0], wide[1], slot]
    pl = {k: v for k, v in zip(["X", "Z", "SLOT"], wr)}
    pl |= {f"TE{i + 1}": p for i, p in enumerate(te)}
    pl |= {f"RB{i + 1}": p for i, p in enumerate(rb)}
    if fb:
        pl["FB"] = fb[0]
    if qb:
        pl["QB"] = qb[0]
    if forced:                                          # named spots win; everyone else fills the rest in chart order
        for group in (["X", "Z", "SLOT"], ["TE1", "TE2", "TE3"], ["RB1", "RB2"], ["FB"], ["QB"]):
            rest = [pl[k] for k in group if k in pl]
            for k in group:
                if k in forced:
                    pl[k] = person(*forced[k], k.rstrip("123") if k[:2] in ("TE", "RB", "QB", "FB") else "WR")
                elif rest:
                    pl[k] = rest.pop(0)
                else:
                    pl.pop(k, None)
    label(list(pl.values()))
    pk = {k: packages[k] for k in ("11", "12", "13", "21", "22") if packages.get(k, 0) >= 0.05}
    return {"players": pl, "packages": pk}


def matchup(off: dict, dteam: str, rec: pd.DataFrame, dz, dp) -> dict:
    """Every regular on one offense against one defense: {lineup key: [multiplier, best zone index, share of his targets there]},
    plus the keys of the breakout candidate (b) and the edge (e)."""
    keys = {p["pid"]: k for k, p in off["players"].items() if p["pos"] in M.POS}
    s = M.score(rec.loc[[i for i in keys if i in rec.index]], dz, dp, dteam)
    edge, brk = M.picks(s)
    return {"b": keys.get(brk), "e": keys.get(edge),
            "m": {keys[i]: [round(float(x.mult), 3), M.ZONES.index(x.best_zone), round(float(x[x.best_zone]), 2)]
                  for i, x in s.iterrows() if x.tgt5 >= 1}}


def build(work: Path, season: int, week: int, also: list[str], plug: dict | None = None) -> dict:
    pbp = pd.read_parquet(work / "pbp.parquet", columns=M.PBP_COLS)
    ro = pd.read_parquet(work / "roster.parquet").dropna(subset=["gsis_id"]).sort_values("week")
    pos = dict(zip(ro.gsis_id, ro.position))
    now = ro[ro.week == ro.groupby("team").week.transform("max")]
    jersey = {k: int(v) for k, v in zip(now.gsis_id, now.jersey_number) if pd.notna(v)}
    inj = pd.read_parquet(work / "inj.parquet")
    inj = inj[inj.game_type == "REG"]
    inj = inj[inj.week == inj.groupby("team").week.transform("max")]      # Thursday teams post first, so each team keeps its own latest
    espn = json.loads((work / "espn.json").read_text()) if (work / "espn.json").exists() else {}
    sched = pd.read_csv(work / "games.csv", low_memory=False)
    done = sched[(sched.season == season) & sched.home_score.notna()]
    last_game = pd.concat([done.set_index("home_team").gameday, done.set_index("away_team").gameday]).groupby(level=0).max().to_dict()
    live_out, cleared = live_status(espn, now, last_game)
    stale = inj[inj.week < week].gsis_id
    inj = inj[~(inj.gsis_id.isin(cleared) & inj.gsis_id.isin(stale))]
    plug = P.resolve(plug or {}, now)
    depth = depth_now(work, now, inj, plug["in"])
    depth = P.apply_out(depth[~depth.gsis_id.isin(live_out - plug["in"])], plug)
    use = {x: RO.usage(pd.read_parquet(work / "snaps.parquet"), id_map(), x) for x in ("offense", "defense")}
    depth, moves = RO.apply(depth, use, plug["in"])
    q = M.targets(pbp, pos)
    g = M.games_played(pbp)
    dz, dp, rec = M.defense_zones(q, g), M.defense_positions(q, g), M.receivers(q, M.offense_snaps(pd.read_parquet(work / "snaps.parquet"), id_map()))
    rec = rec[rec.last_week > q.week.max() - 5]        # someone who has played lately
    reg = pbp[(pbp.season_type == "REG") & (pbp.two_point_attempt != 1)]
    team = pd.DataFrame({"pass": q.groupby("defteam").yds.sum() / g, "rush": reg[reg.rush_attempt == 1].groupby("defteam").rushing_yards.sum() / g})
    rb = reg[(reg.rush_attempt == 1) & reg.rusher_player_id.map(pos).isin(["RB", "FB"])]
    team["rbrush"] = rb.groupby("defteam").rushing_yards.sum() / g
    scheme, su = sharp_table(work, "scheme")
    ypt, _ = sharp_table(work, "pos")
    fr, _ = sharp_table(work, "front")
    pers = json.loads((work / "personnel.json").read_text())["teams"]
    ds = defender_stats(work)

    defenses, offenses = {}, {}
    for t in sorted(g.index):
        d = defense_side(t, depth, jersey, ds, plug["defense"].get(t, {}))
        z = dz[dz.defteam == t]
        d["zones"] = {p: {r.zone: [round(r.yds_pg, 1), round(r.rec_pg, 1), int(r.rank), round(r.share, 3), round(r.heat, 3), int(r.tgt)]
                          for r in z[z.p == p].itertuples()} for p in ["ALL"] + M.POS}
        d["pos"] = {r.pos: [round(r.yds_pg, 1), round(r.rec_pg, 1), int(r.yds_pg_rank), int(r.rec_pg_rank), int(r.td)] for r in dp[dp.defteam == t].itertuples()}
        rk = lambda s: int(s.rank(method="min")[t])
        d["team"] = {k: [round(team.loc[t, k], 1), rk(team[k])] for k in team}
        d["ypt"] = {k: [float(ypt.loc[t, c]), rk(ypt[c])] for k in ("slot", "outside") for c in ypt.columns if k in c}
        d["scheme"] = {"man": float(scheme.loc[t, "man rate"]), "zone": float(scheme.loc[t, "zone rate"]),
                       "sub": float(fr.loc[t, [c for c in fr if "sub" in c][0]])}
        d["games"] = int(g[t])
        defenses[t] = d
        offenses[t] = offense_side(t, depth, jersey, rec, pers[t]["personnel"]["packages"], plug["offense"].get(t, {}))
    avg7 = DE.attach(defenses, DE.recent(pd.read_parquet(work / "pfr.parquet"), id_map()))
    everyone = dict(zip(ro.gsis_id, ro.full_name))
    DE.logs(defenses, pd.read_parquet(work / "pfr.parquet"), id_map(), pbp, everyone, {i: M.position_group(x) for i, x in pos.items() if M.position_group(x)})
    for d in defenses.values():
        for p in d["players"].values():
            if t_ := DE.versus_best(p):
                p["best"] = t_
    cut = stars(defenses)
    sched = pd.read_csv(work / "games.csv", low_memory=False)
    sched = sched[(sched.season == season) & ((sched.week == week) | sched.game_id.isin(also))].sort_values(["gameday", "gametime"])
    games = []
    for r in sched.itertuples():
        games.append({"id": r.game_id, "away": r.away_team, "home": r.home_team, "week": int(r.week), "day": r.weekday[:3], "date": r.gameday, "time": r.gametime})
    picks = {d: {o: matchup(offenses[o], d, rec, dz, dp) for o in offenses if o != d} for d in defenses}
    reads = P.attach_reads(plug, offenses, defenses)
    try:
        snaps = pd.read_parquet(work / "snaps.parquet")
        L, why = Y.load(work, pos), ""
        cov, shares = Y.attach(L, defenses, offenses, rec, Y.groups(snaps, id_map()))
        meet = MM.find(defenses, offenses, shares)
    except Exception as e:                                        # noqa: BLE001  the map stands without these layers, and says so
        L, cov, meet, why = None, {}, {}, f"{type(e).__name__}: {e}"[:200]
        print(f"coverage map: WARNING no QB, route or coverage layer ({why})")
    layer = Y.status(L, season, int(q.week.max()), str(depth.dt.max())[:10], why, (espn.get("retrieved_utc") or "")[:10])
    before = last_starters(pd.read_parquet(work / "pbp.parquet", columns=M.PBP_COLS + ["passer_player_id"]), everyone)
    for g_ in games:
        r = sched[sched.game_id == g_["id"]].iloc[0]
        g_["qb_note"] = [n for t, s in ((g_["away"], r.away_qb_name), (g_["home"], r.home_qb_name)) if "QB" in offenses[t]["players"]
                         for n in qb_notes(t, offenses[t]["players"]["QB"]["name"], before.get(t), s, espn)]
    for t in offenses:
        live = {P.norm(r["player"] or ""): r for r in (espn.get("teams") or {}).get(t, [])}
        RO.tag(t, offenses[t]["players"], use["offense"], live)
        RO.tag(t, defenses[t]["players"], use["defense"], live)
    for o in [*offenses.values(), *defenses.values()]:
        for p in o["players"].values():
            for k in ("pid", "left", "adot", "right"):
                p.pop(k, None)
    return {"games": games, "cov": cov, "moves": {t: [RO.moved(m) for m in moves if m["team"] == t] for t in {m["team"] for m in moves}}, "layers": layer, "weak_test": DE.plain(), "avg7": avg7, "meet": meet, "meet_test": MM.plain(), "picks": picks, "reads": reads, "plug": {k: plug[k] for k in ("as_of", "source", "changes")}, "def": defenses, "off": offenses, "names": NAMES, "star_cut": cut,
            **lately(work, season, sorted(g.index)), "pulled": (work / "pulled_utc.txt").read_text(), "through_week": int(q.week.max()), "sharp_updated": su}


def lately(work: Path, season: int, teams: list[str]) -> dict:
    """What each defense's last three finished maps showed. A missing charting feed never stops the map itself."""
    try:
        S = PG.prepare(PG.load(work, season), id_map())
        last = int(S["pbp"].week.max())
        R = PG.review(S, set(range(last - 4, last + 1)))
    except Exception as e:                                        # noqa: BLE001  a late or changed feed
        print(f"coverage map: recent games left out ({e!r})")
        R = []
    return {"recent": {t: PG.recent(R, t) for t in teams}, "tests": PG.plain(PG.VERDICTS)}


def history(work: Path, season: int) -> list[dict]:
    """Every finished game for the page's finished view."""
    S = PG.prepare(PG.load(work, season), id_map())
    sched = pd.read_csv(work / "games.csv", low_memory=False)
    return F.past(work, season, S, PG.review(S), sched[sched.season == season])


def backtest_text() -> dict:
    """Pooled big-game rates from the saved walk-forward runs (backtest.py)."""
    runs = [json.loads(f.read_text()) for f in sorted(HERE.glob("backtest_20*.json"))]
    pool = lambda k, who, n: sum(r[k]["boom"][who] * r[k][n] for r in runs) / sum(r[k][n] for r in runs)
    return {f"__BT_{tag}{s}__": f"{100 * pool(k, who, n):.0f}%" for tag, k in (("BREAK", "breakout"), ("EDGE", "strong_edge"))
            for s, who, n in (("", "pick", "n_picks"), ("_O", "others", "n_others"))}


def render(data: dict, past: list[dict] = ()) -> str:
    data = data | {"done": [[g["id"], g["week"], g["score"]] for g in past]}
    zipped = base64.b64encode(gzip.compress(json.dumps(list(past), separators=(",", ":"), allow_nan=False).encode(), mtime=0)).decode()
    turf = "data:image/jpeg;base64," + base64.b64encode((HERE / "turf.jpg").read_bytes()).decode()
    js = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    page = (HERE / "template.html").read_text()
    for k, v in backtest_text().items():
        page = page.replace(k, v)
    return page.replace("__TURF__", turf).replace("__PAST__", zipped).replace("__DATA__", js)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--also", nargs="*", default=[], help="extra game ids to put first, such as tonight's game")
    ap.add_argument("--plug", type=Path, help="depth-chart changes and AI reads (see AI_GUIDE.md)")
    ap.add_argument("--work", type=Path, default=Path("/tmp/coverage_map_work"))
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if not a.no_fetch:
        fetch(a.work, a.season)
    data = build(a.work, a.season, a.week, a.also, P.load(a.plug))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(render(data, history(a.work, a.season)))
    (a.out.parent / "data.json").write_text(json.dumps(data, indent=1))
    n = B.write(data, a.out.parent / "briefs")
    for c in data["plug"]["changes"]:
        print("plugged in:", c)
    print(f"{n} briefs in {a.out.parent / 'briefs'}")
    print(f"{a.out}: {len(data['games'])} games, through week {data['through_week']}, star cut {data['star_cut']} yds/g")


if __name__ == "__main__":
    main()
