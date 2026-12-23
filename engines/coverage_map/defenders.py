"""What each corner, linebacker and safety has given up in coverage over his last seven games (PFR charting, through nflverse).

Not PFF: its terms bar extracting its data by any means, handing it to an AI tool, or republishing it. PFR charts the same things: targets,
catches, yards, touchdowns and interceptions when he was the man in coverage, and missed tackles. The two charters can disagree on a play.
`python -m engines.coverage_map.defenders` checks whether a bad seven games says anything about the next one (defenders_check.json).
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

LAST = 7
MIN_GAMES, MIN_TARGETS = 4, 10          # fewer than this over the window is shown but never ranked or flagged
GROUPS = {"CB": "Cornerbacks", "LB": "Linebackers", "S": "Safeties"}
VERDICT = Path(__file__).with_name("defenders_check.json")
COLS = {"def_targets": "tgt", "def_completions_allowed": "rec", "def_yards_allowed": "yds", "def_receiving_td_allowed": "td", "def_ints": "int",
        "def_missed_tackles": "mt"}


def rating(t: float, c: float, y: float, td: float, i: float) -> float | None:
    """NFL passer rating on throws at him."""
    if t <= 0:
        return None
    part = lambda v: min(max(v, 0), 2.375)
    return round(100 * (part((c / t - .3) * 5) + part((y / t - 3) * .25) + part(td / t * 20) + part(2.375 - i / t * 25)) / 6, 1)


def recent(pfr: pd.DataFrame, gsis_by_pfr: dict, last: int = LAST) -> dict:
    """{gsis id: his last seven charted games this season, any team}."""
    a = pfr[pfr.game_type == "REG"].assign(gsis_id=lambda d: d.pfr_player_id.map(gsis_by_pfr)).dropna(subset=["gsis_id"]).rename(columns=COLS)
    a = a.sort_values("week").groupby("gsis_id").tail(last)
    out = {}
    for i, d in a.groupby("gsis_id"):
        s = {k: int(d[k].fillna(0).sum()) for k in COLS.values()}
        n = len(d)
        out[i] = {"g": n, "from": int(d.week.min()), "to": int(d.week.max()), **s, "ypg": round(s["yds"] / n, 1), "rpg": round(s["rec"] / n, 1), "tpg": round(s["tgt"] / n, 1),
                  "ypt": round(s["yds"] / s["tgt"], 1) if s["tgt"] else None, "rate": rating(*(s[k] for k in ("tgt", "rec", "yds", "td", "int")))}
    return out


def attach(defenses: dict, by_id: dict) -> dict:
    """Put last seven games on every drawn defender, rank him among the drawn men at his position, and average each group by team.
    Rank 1 allows the fewest yards a game. weak = the worst quarter of his position.
    Returns what the average ranked man at each position allows: {group: {ypg, rpg, n}}."""
    mean = {}
    pool = {g: [] for g in GROUPS}
    for t, d in defenses.items():
        for p in d["players"].values():
            if p["pos"] in GROUPS and p["pid"] in by_id:
                p["l7"] = dict(by_id[p["pid"]])
                if p["l7"]["g"] >= MIN_GAMES and p["l7"]["tgt"] >= MIN_TARGETS:
                    pool[p["pos"]].append((t, p["l7"]))
    for g, men in pool.items():
        if not men:
            continue
        v = pd.Series([m["ypg"] for _, m in men], dtype=float)
        mean[g] = {"ypg": round(float(v.mean()), 1), "rpg": round(float(np.mean([m["rpg"] for _, m in men])), 1), "n": len(men)}
        for (_, m), r in zip(men, v.rank(method="min")):
            m |= {"avg": mean[g]["ypg"], "rank": int(r), "of": len(men), "weak": bool(r > .75 * len(men))}
        team = pd.DataFrame([(t, m["yds"], m["tgt"], m["rec"], m["g"]) for t, m in men], columns=["t", "yds", "tgt", "rec", "g"]).groupby("t")
        avg = team.apply(lambda x: pd.Series({"ypg": (x.yds / x.g).mean(), "rpg": (x.rec / x.g).mean(), "ypt": x.yds.sum() / x.tgt.sum(), "n": len(x)}))
        rk = avg.ypg.rank(method="min")
        for t in avg.index:
            defenses[t].setdefault("cover7", {})[g] = {"ypg": round(avg.ypg[t], 1), "rpg": round(avg.rpg[t], 1), "ypt": round(avg.ypt[t], 1), "n": int(avg.n[t]),
                                                       "rank": int(rk[t]), "of": len(avg)}
    return mean


FACED = {"CB": ("WR",), "S": ("WR", "TE"), "LB": ("TE", "RB")}


def logs(defenses: dict, pfr: pd.DataFrame, gsis_by_pfr: dict, pbp: pd.DataFrame, names: dict, group: dict) -> None:
    """p["log"], newest first: [week, opponent, targets, catches, yards, TD he allowed, [[player, "WR4", yards, catches], ...]].

    The players are the opponent's two biggest producers in that game at the positions he usually covers, with their season rank in receiving yards
    a game. Charting gives what he allowed in the game, not to whom, so a name here is who produced that day, not proof it came against him."""
    r = pbp[(pbp.season_type == "REG") & (pbp.two_point_attempt != 1) & pbp.receiver_player_id.notna()]
    r = r.assign(pos=r.receiver_player_id.map(group), y=r.receiving_yards.fillna(0)).dropna(subset=["pos"])
    g = r.groupby(["posteam", "week", "receiver_player_id", "pos"]).agg(y=("y", "sum"), c=("complete_pass", "sum")).reset_index().sort_values("y", ascending=False)
    s = g.groupby(["receiver_player_id", "pos"]).y.agg(["mean", "size"]).reset_index()
    s = s[s["size"] >= MIN_GAMES]
    rank = dict(zip(s.receiver_player_id, s.pos + s.groupby("pos")["mean"].rank(ascending=False, method="min").astype(int).astype(str)))
    day = {k: v for k, v in g.groupby(["posteam", "week"])}
    a = pfr[pfr.game_type == "REG"].assign(gsis_id=lambda d: d.pfr_player_id.map(gsis_by_pfr)).dropna(subset=["gsis_id"]).sort_values("week")
    mine = {k: v.tail(LAST).iloc[::-1] for k, v in a[a.gsis_id.isin({p["pid"] for d in defenses.values() for p in d["players"].values()})].groupby("gsis_id")}
    n = lambda v: 0 if pd.isna(v) else int(v)
    for d in defenses.values():
        for p in d["players"].values():
            if p["pos"] not in FACED or p["pid"] not in mine:
                continue
            p["log"] = []
            for x in mine[p["pid"]].itertuples():
                t = day.get((x.opponent, x.week))
                top = [] if t is None else [[names.get(q.receiver_player_id, "?"), rank.get(q.receiver_player_id, q.pos), int(q.y), int(q.c)]
                                            for q in t[t.pos.isin(FACED[p["pos"]])].head(2).itertuples()]
                p["log"].append([int(x.week), x.opponent, n(x.def_targets), n(x.def_completions_allowed), n(x.def_yards_allowed), n(x.def_receiving_td_allowed), top])


def versus_best(p: dict, best: int = 12) -> str | None:
    """A corner's yards a game when the offense's top two that day included a top-12 receiver, against his other games."""
    if p["pos"] != "CB" or not p.get("log"):
        return None
    hard = [any(q[1].startswith("WR") and q[1][2:].isdigit() and int(q[1][2:]) <= best for q in x[6]) for x in p["log"]]
    a, b = [x[4] for x, h in zip(p["log"], hard) if h], [x[4] for x, h in zip(p["log"], hard) if not h]
    if not a or not b:
        return None
    return (f"{np.mean(a):.0f} yards a game in {len(a)} against offenses where a top-{best} receiver led the way, {np.mean(b):.0f} in the other {len(b)}")


def plain() -> str:
    """The check, in words, for the page and the brief."""
    if not VERDICT.exists():
        return ""
    v = json.loads(VERDICT.read_text())
    p = [f"{GROUPS[g].lower()} allowed {v[g]['weak_next']} yards against {v[g]['rest_next']} for the rest" for g in GROUPS]
    return (f"Checked on {v['seasons'][0]} to {v['seasons'][1]}: in their next game, worst-quarter " + ", ".join(p) + ". So most of a bad stretch does not "
            "carry over, and seven games predicted no better than the season average. A man who has only just started playing more ranks well on "
            "yards a game because he was rarely on the field, so read yards a target with it.")


def check(a: pd.DataFrame, last: int = LAST, draws: int = 1000) -> dict:
    """a: one row per defender-game with season, week, pid, grp, yds, tgt. Earlier games only: worst quarter of the position on yards a game
    over the last seven, against everyone else, on yards allowed in the next game. 95% intervals resample players."""
    a = a.sort_values(["pid", "season", "week"])
    g = a.groupby(["pid", "season"])
    a = a.assign(n=g.cumcount(), l7=g.yds.transform(lambda x: x.shift().rolling(last).mean()), t7=g.tgt.transform(lambda x: x.shift().rolling(last).sum()),
                 season_avg=g.yds.transform(lambda x: x.shift().expanding().mean()))
    b = a[(a.n > last) & (a.t7 >= MIN_TARGETS)]                # more than seven earlier games, so the two averages differ
    out, rng = {"seasons": [int(a.season.min()), int(a.season.max())]}, np.random.default_rng(7)
    for grp, x in b.groupby("grp"):
        w = (x.groupby(["season", "week"]).l7.rank(pct=True) > .75).to_numpy()
        y = x.yds.to_numpy(float)
        ids = pd.factorize(x.pid)[0]
        S = np.stack([np.bincount(ids, v) for v in (w * y, w * 1.0, ~w * y, ~w * 1.0)], axis=1)
        D = rng.multinomial(len(S), np.full(len(S), 1 / len(S)), size=draws) @ S
        out[grp] = {"n": len(x), "weak_last7": round(float(x.l7[w].mean()), 1), "weak_next": round(float(y[w].mean()), 1), "rest_next": round(float(y[~w].mean()), 1),
                    "gap_ci95": [round(float(v), 1) for v in np.percentile(D[:, 0] / D[:, 1] - D[:, 2] / D[:, 3], [2.5, 97.5])],
                    "corr_last7": round(float(x.l7.corr(x.yds)), 3), "corr_season": round(float(x.season_avg.corr(x.yds)), 3)}
    return out


def main():
    from .build import NFLVERSE, ROOT
    from .layers import GROUP
    ap = argparse.ArgumentParser(description="Does a bad seven games in coverage carry over?")
    ap.add_argument("--work", type=Path, default=Path("/tmp/coverage_map_work"))
    ap.add_argument("--season", type=int, default=2026)
    a = ap.parse_args()
    frames = []
    for y in range(a.season - 4, a.season + 1):
        now = y == a.season
        p = pd.read_parquet(a.work / "pfr.parquet" if now else ROOT / f"data/historical/nflverse/pfr_advstats/advstats_week_def_{y}.parquet")
        f = a.work / ("snaps.parquet" if now else f"snaps_{y}.parquet")
        if not f.exists():
            urllib.request.urlretrieve(f"{NFLVERSE}/snap_counts/snap_counts_{y}.parquet", f)
        s = pd.read_parquet(f, columns=["week", "pfr_player_id", "position", "defense_snaps", "game_type"])
        s = s[(s.game_type == "REG") & (s.defense_snaps >= 20)].drop(columns="game_type")
        frames.append(p[p.game_type == "REG"].merge(s, on=["week", "pfr_player_id"]))
    d = pd.concat(frames)
    d = pd.DataFrame({"season": d.season, "week": d.week, "pid": d.pfr_player_id, "grp": d.position.map(GROUP), "yds": d.def_yards_allowed.fillna(0),
                      "tgt": d.def_targets.fillna(0)}).dropna(subset=["grp"])
    r = check(d)
    VERDICT.write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps(r))


if __name__ == "__main__":
    main()
