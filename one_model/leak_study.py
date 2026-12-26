"""Does the Leak Finder know anything the projection does not? Walk-forward, finished games of 2025 and 2026.

    python -m one_model.leak_study --write

Each player-game is scored from earlier weeks only, then set against the miss of the brain's own walk-forward forecast.
`slope` is the extra miss, in units of the usual miss, for one standard step up in the score. HELD needs both seasons clear of
zero in the right direction and a smaller miss on 2026 with a correction fitted on 2025. Defenders are those who played in the
two games before, and the quarterback is the one who started, which is known before kickoff.
"""
from __future__ import annotations

import argparse
import glob
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from engines.coverage_map import model as M
from engines.intelligence.reason import clear
from one_model import air_leak as A, ground_leak as G, leak_common as K

SEASONS, FIRST = (2025, 2026), 6
KEY = ["game_id", "player_id"]


def week_rows(job):
    s, w = job
    D = K.load(s)
    now = D["pbp"][(D["pbp"].season == s) & (D["pbp"].week == w)]
    if now.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    C, air, ground = K.cut(D, w), [], []
    TA, TG = A.tables(C), G.tables(C)
    for gid, g in now.groupby("game_id"):
        for off, o in g[g.posteam.notna()].groupby("posteam"):
            d = o.defteam.dropna().iloc[0]
            t = o[(o.qb_dropback == 1) & o.passer_player_id.notna()]
            ids = [i for i in K.back_in_time(C, off, "offense") if i in TA["r"].index and TA["r"].tgt5[i] >= A.MIN_TARGETS]
            if len(t):
                r = A.rate(C, TA, off, d, t.passer_player_id.iloc[0], ids)
                air.append(r.drop(columns=["mix", "men"], errors="ignore").assign(game_id=gid))
            rb = [i for i in K.back_in_time(C, off, "offense", least=.1) if M.position_group(C["pos"].get(i)) == "RB"]
            r = G.rate(C, TG, off, d, rb)
            if len(r):
                ground.append(r[r.carries / r.games >= G.MIN_CARRIES].drop(columns=["lanes", "mix"]).assign(game_id=gid))
    m = TA["men"].reset_index()[["pid", "grp", "label", "ratio", "avg", "snap"]].merge(D["pfr"][D["pfr"].week == w][["pid", "game_id", "yds", "tgt"]], on="pid").assign(season=s)
    return pd.concat(air), pd.concat(ground), m


def one(d, x, scale):
    """Slope of the forecast's miss on the score, by season, and the 2025-fitted correction tried on 2026."""
    d = d[d[x].notna() & (d.q50 > 0)].copy()
    d["z"] = d[x].map(np.log)
    d["z"] = (d.z - d.z.mean()) / d.z.std()
    d["miss"] = (d.actual - d.q50) / scale
    r = {str(s): {"forecasts": len(g), "slope": clear(g.z * (g.miss - g.miss.mean()), g.game_id)} for s, g in d.groupby("season")}
    a, b = d[d.season == 2025], d[d.season == 2026]
    k = np.linalg.lstsq((a.z * a.q50).to_numpy()[:, None], (a.actual - a.q50).to_numpy(), rcond=None)[0][0]
    r["correction_from_2025"] = {"per_step": round(float(k), 4), "miss_removed_2026": clear((b.actual - b.q50).abs() - (b.actual - b.q50 * (1 + k * b.z)).abs(), b.game_id), "average_miss_2026": round(float((b.actual - b.q50).abs().mean()), 3)}
    return r


def breakout(d, x):
    """Top quarter of the score: how often he broke out, against the chance the projection already gave him."""
    d = d[d[x].notna() & d.breakout_chance.notna()].copy()
    d["hit"] = (d.actual >= np.maximum(1.5 * d.usual, 60)) * 1.0
    out = {}
    for s, g in d.groupby("season"):
        t = g[x] >= g[x].quantile(.75)
        out[str(s)] = {"top_quarter": int(t.sum()), "hit": round(float(g.hit[t].mean()), 3), "we_said": round(float(g.breakout_chance[t].mean()), 3), "others_hit": round(float(g.hit[~t].mean()), 3),
                       "over_what_we_said": clear(g.hit[t] - g.breakout_chance[t], g.game_id[t])}
    return out


def limiters(m):
    """Yards allowed in the next game by the label he carried into it, against men labelled AVERAGE at his position that season."""
    m = m[(m.snap >= K.REGULAR) & m.avg.notna()].assign(yds=lambda d: d.yds.fillna(0.0))
    base = m[m.label == "AVERAGE"].groupby(["season", "grp"]).yds.mean()
    m = m.assign(v=m.yds - [base[k] for k in zip(m.season, m.grp)])
    return {f"{l} {g}": {"next_games": len(d), "yards": round(float(d.yds.mean()), 1), "against_average_men": clear(d.v, d.game_id), "seasons": {str(s): clear(z.v, z.game_id) for s, z in d.groupby("season")}}
            for (l, g), d in m[m.label.isin(["LIMITS", "GIVES UP"])].groupby(["label", "grp"])}


def plain_season(d, x, scale):
    """The same slope against his own usual game, which shows a real effect the projection may already carry."""
    d = d[d[x].notna() & d.usual.notna()].assign(z=lambda q: np.log(q[x]))
    v = (d.z - d.z.mean()) / d.z.std() * ((d.actual - d.usual) / scale - ((d.actual - d.usual) / scale).mean())
    return {str(s): clear(v[d.season == s], d.game_id[d.season == s]) for s in SEASONS}


def decide(markets):
    """One verdict for a score over its markets."""
    good = bad = 0
    for r in markets.values():
        a, b, c = r["2025"]["slope"], r["2026"]["slope"], r["correction_from_2025"]["miss_removed_2026"]
        good += bool(a and b and c and a[1] > 0 and b[1] > 0 and c[1] > 0)
        bad += bool(a and b and a[2] < 0 and b[2] < 0)
    return "HELD" if good * 2 > len(markets) else "AGAINST" if bad * 2 > len(markets) else "NOT PROVEN"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args(argv)
    jobs = [(s, w) for s in SEASONS for w in range(FIRST, 19)]
    with ProcessPoolExecutor(a.jobs) as ex:
        air, ground, men = (pd.concat(x, ignore_index=True) for x in zip(*ex.map(week_rows, jobs, chunksize=13)))
    S = pd.concat(pd.read_csv(f) for f in sorted(glob.glob(str(K.ROOT / "research/learning_state/brain/scores/*.csv.gz")))[-1:])
    out = {"about": __doc__.split("\n")[0], "seasons": list(SEASONS), "from_week": FIRST, "scale": {}}
    for kind, f, marks, brk in (("air", air, A.MARKETS, "rec_yds"), ("ground", ground, G.MARKETS, "rush_yds")):
        f = f.rename(columns={"pid": "player_id"}).drop(columns=["team", "pos", "g", "games"], errors="ignore")
        out["scale"][kind] = [round(float(v), 4) for v in np.quantile(f.leak, np.linspace(0, 1, 41))]
        d = S[S.season.isin(SEASONS)].merge(f, on=KEY)
        parts = ["leak"] + (["zone", "position", "defender"] if kind == "air" else [])
        sc = {m: float((S[S.market == m].actual - S[S.market == m].q50).abs().mean()) for m in marks}
        R = {p: {m: one(d[d.market == m], p, sc[m]) for m in marks} for p in parts}
        v = decide(R["leak"])
        out[kind] = {"verdict": v, "player_games": int(len(d.drop_duplicates(KEY))), "games": int(d.game_id.nunique()), "markets": R["leak"], "slope_against_his_usual": {m: plain_season(d[d.market == m], "leak", sc[m]) for m in marks}, "breakout": breakout(d[d.market == brk], "leak"),
                     **({"parts": {p: R[p] for p in parts[1:]}} if kind == "air" else {})}
        n = out[kind]["player_games"]
        what = "The air leak score" if kind == "air" else "The ground leak score"
        out[kind]["plain"] = {"HELD": f"{what} added to the projections in both seasons ({n} player-games).",
                              "NOT PROVEN": f"{what} explains a matchup. On {n} past player-games it did not make the projections better, so it moves no number.",
                              "AGAINST": f"{what} pointed the wrong way on {n} past player-games. Treat it as background only."}[v]
    out["defender_labels"] = limiters(men)
    word = {"CB": "cornerbacks", "S": "safeties", "LB": "linebackers"}
    held = lambda l, sign: [word[g] for g in word if (c := out["defender_labels"].get(f"{l} {g}")) and all(sign * v[1] > 0 and sign * v[2] > 0 for v in c["seasons"].values())]
    lim, giv = held("LIMITS", -1), held("GIVES UP", 1)
    out["defender_plain"] = ("Defender labels, next game, both seasons: " + (f"LIMITS carried over for {' and '.join(lim)}" if lim else "LIMITS was not proven for any position")
                             + (f"; GIVES UP carried over for {' and '.join(giv)}." if giv else "; GIVES UP was not proven for any position."))
    if a.write:
        K.CHECK.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
