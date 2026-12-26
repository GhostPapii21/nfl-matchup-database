"""Remember games by their situation: why a read was wrong, whether that pattern is real, and which coming games look like it.

`situations.json` holds one entry per "why" question from a finished game, with the kind of game it was. Each run tests the
pattern on every past game (2023 to 2025, then 2026), then looks for coming games in the same situation. A pattern that did
not hold is still kept, so the same wrong idea is not used again. Nothing here changes a projection.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence.reason import clear, says

FILE = Path(__file__).with_name("situations.json")
LOOK = ["spread", "points", "own_proe", "own_pass", "d_pass", "d_run", "d_proe", "opp_pass"]     # what a game looked like before kickoff
OUT = {"pass_lean": "pass rate over expected, against its own recent games", "rb1_carries": "lead back carries against his usual", "wr1_yards": "top receiver yards against his usual",
       "te1_yards": "top tight end yards against his usual", "rb_catch_yards": "running back receiving yards against usual"}
NAMES = {"own_pass": "own passing", "d_pass": "the pass defense they face", "d_run": "the run defense they face", "d_proe": "how often opponents throw on that defense", "opp_pass": "the other team's passing"}


def _trail(d, key, col):
    return d.groupby(key)[col].transform(lambda s: s.shift().ewm(halflife=5, min_periods=4).mean())


def results(hist):
    """One row per team and game: how it played."""
    d = hist.plays
    run = d[(d.rush_attempt == 1) & (d.qb_scramble != 1) & (d.qb_kneel != 1)]
    t = hist.teams[["game_id", "season", "week", "team", "opp", "spread", "total", "proe", "tgt"]].copy()
    for n, q in (("epa_pass", d[d.qb_dropback == 1]), ("epa_run", run)):
        t = t.merge(q.groupby(["game_id", "posteam"]).epa.mean().rename(n).rename_axis(["game_id", "team"]).reset_index(), on=["game_id", "team"], how="left")
    return t.assign(k=t.season * 100 + t.week, points=(t.total + t.spread) / 2)


def players(hist, t):
    """Lead back, top receiver and top tight end by work before the game, with what each did against his usual."""
    p = hist.players[["game_id", "season", "week", "team", "player_id", "pos", "targets", "rec_yds", "carries"]].merge(t[["game_id", "team", "tgt"]], on=["game_id", "team"]).sort_values(["season", "week"], kind="stable")
    p["share"] = p.targets / p.tgt.clip(lower=1)
    for c in ("share", "targets", "rec_yds", "carries"):
        p["u_" + c] = p.groupby("player_id")[c].transform(lambda s: s.shift().ewm(halflife=4, min_periods=4).mean())
    p = p[p.u_share.notna()]
    first = lambda pos, by: p[p.pos == pos].sort_values(["game_id", "team", by], ascending=[True, True, False], kind="stable").drop_duplicates(["game_id", "team"]).set_index(["game_id", "team"])
    w, e, r = first("WR", "u_share"), first("TE", "u_share"), first("RB", "u_carries")
    rb = p[p.pos == "RB"].groupby(["game_id", "team"])[["rec_yds", "u_rec_yds"]].sum()
    return pd.DataFrame({"wr1_yards": w.rec_yds - w.u_rec_yds, "wr1_held": (w.share <= .7 * w.u_share).astype(float).where(w.u_share >= .22), "te1_yards": e.rec_yds - e.u_rec_yds, "rb1_carries": (r.carries - r.u_carries).where(r.u_carries >= 8), "rb_catch_yards": rb.rec_yds - rb.u_rec_yds}).reset_index()


def frame(hist, coming=None):
    """Every team game with what was known before it. Coming games get the same columns and no result."""
    t = results(hist)
    x = t.merge(players(hist, t), on=["game_id", "team"], how="left")
    if coming is not None:
        c = coming["teams"]
        x = pd.concat([x, pd.DataFrame({"game_id": c.game_id, "season": c.season, "week": c.week, "team": c.team, "opp": c.opp, "spread": c.spread, "total": c.total, "points": (c.total + c.spread) / 2, "k": c.season * 100 + c.week})], ignore_index=True)
    x = x.sort_values(["k", "game_id", "team"], kind="stable").reset_index(drop=True)
    for n, key, col in (("own_proe", "team", "proe"), ("own_pass", "team", "epa_pass"), ("d_proe", "opp", "proe"), ("d_pass", "opp", "epa_pass"), ("d_run", "opp", "epa_run")):
        x[n] = _trail(x, key, col)
    x = x.merge(x[["game_id", "team", "own_pass"]].rename(columns={"team": "opp", "own_pass": "opp_pass"}), on=["game_id", "opp"], how="left")
    return x.assign(pass_lean=x.proe - x.own_proe)


def edges(x):
    """Cut points from 2023 to 2025 only."""
    p = x[x.season < 2026]
    return {c: (p[c].quantile(.25), p[c].quantile(.75)) for c in LOOK}


def match(x, when, cut):
    """Rows in the situation. 'high' and 'low' are the top and bottom quarter of 2023 to 2025; numbers are exact limits."""
    k = pd.Series(True, index=x.index)
    for c, v in when.items():
        if v == "high":
            k &= x[c] >= cut[c][1]
        elif v == "low":
            k &= x[c] <= cut[c][0]
        elif isinstance(v, list):
            k &= x[c].between(*v)
        else:
            k &= x[c] == v
    return k


def test(x, items, cut):
    """Each pattern against all other games in the same period."""
    out = []
    for q in items:
        r = {k: q.get(k) for k in ("id", "game", "read", "happened", "why", "question", "when", "outcome", "expect", "use")}
        if q.get("outcome"):
            z = x[x[q["outcome"]].notna() & (x[LOOK].notna().all(axis=1))]
            k = match(z, q["when"], cut)
            for n, s in (("2023 to 2025", z.season < 2026), ("2026", z.season == 2026)):
                a = z[k & s]
                r[n] = {"games": len(a), "result": clear(a[q["outcome"]] - z[~k & s][q["outcome"]].mean(), a.game_id)}
            v = [says(r[n]["result"], q["expect"]) for n in ("2023 to 2025", "2026")]
            r["verdict"] = "HELD" if v == ["agrees"] * 2 else "TOO FEW" if "too few" in v else "WRONG" if "against" in v else "NOT PROVEN"
        else:
            r["verdict"] = "OPEN"
        out.append(r)
    return out


def similar(x, n=40):
    """For each game, the most alike past games, from earlier weeks only, and what happened in them on average."""
    z = x[x[LOOK].notna().all(axis=1)].reset_index(drop=True)
    past = z[z.season < 2026]
    v = ((z[LOOK] - past[LOOK].mean()) / past[LOOK].std()).to_numpy(float)
    k, near = z.k.to_numpy(), {}
    for i in np.flatnonzero((z.season >= 2024) | (z.k == z.k.max())):
        o = np.flatnonzero(k < k[i])
        if len(o) < 200:
            continue
        near[i] = o[np.argsort(((v[o] - v[i]) ** 2).sum(1), kind="stable")[:n]]
    says_ = pd.DataFrame({c: {i: z.loc[j, c].mean() for i, j in near.items()} for c in OUT})
    return z, near, says_


def recall(hist, coming=None):
    """For the learner: how much more than expected teams threw in the most alike earlier games."""
    z, _, guess = similar(frame(hist, coming))
    return z.loc[guess.index, ["game_id", "team"]].assign(alike_lean=guess.pass_lean)


def recall_worth(z, guess):
    """Does what happened in alike games say anything about this one? Correlation with an interval, by season."""
    out = {}
    for c in OUT:
        d = z.loc[guess.index].assign(g=guess[c])
        r = {}
        for s in (2025, 2026):
            q = d[(d.season == s) & d[c].notna() & d.g.notna()]
            if len(q) < 60:
                r[str(s)] = None
                continue
            a, b = (q.g - q.g.mean()) / q.g.std(), (q[c] - q[c].mean()) / q[c].std()
            r[str(s)] = clear(a * b, q.game_id)
        out[c] = {**r, "useful": bool(r["2025"] and r["2026"] and r["2025"][1] > 0 and r["2026"][1] > 0)}
    return out


def alike(z, near, i, worth):
    """In words: this team's own closest past games, then the league's."""
    r = z.loc[i]
    own = [j for j in near[i]]
    mine = z[(z.team == r.team) & (z.k < r.k)]
    past = z[z.season < 2026]
    d = (((mine[LOOK] - r[LOOK].astype(float)) / past[LOOK].std()) ** 2).sum(axis=1).sort_values(kind="stable").index[:3]
    return {"team": r.team, "opp": r.opp, "its_closest": [f"{z.season[j]} week {z.week[j]} {'at' if not z.game_id[j].endswith(r.team) else 'vs'} {z.opp[j]}" + (f": lead back {z.rb1_carries[j]:+.0f} carries" if z.rb1_carries[j] == z.rb1_carries[j] else "") + (f", passed {z.pass_lean[j]:+.0f} points" if z.pass_lean[j] == z.pass_lean[j] else "") for j in d],
            "league": {c: round(float(z.loc[own, c].mean()), 1) for c in OUT if worth[c]["useful"]}}


def autopsy(d, gid):
    """The facts behind a "why" question: what each team chose by quarter, who carried and who was thrown to, and at what score."""
    d = d[(d.game_id == gid) & d.posteam.notna() & ((d.pass_attempt == 1) | (d.rush_attempt == 1)) & (d.two_point_attempt != 1) & (d.qb_kneel != 1)]
    o = []
    for t, z in d.groupby("posteam"):
        o.append(f"{t}")
        for q, g in z.groupby("qtr"):
            c = g[(g.rush_attempt == 1) & (g.qb_scramble != 1)].groupby("rusher_player_name").rushing_yards.agg(["size", "sum"]).sort_values("size", ascending=False)
            r = g[g.pass_attempt == 1].groupby("receiver_player_name").size().sort_values(ascending=False)
            o.append(f"  Q{q:.0f} score {g.score_differential.min():+.0f} to {g.score_differential.max():+.0f}, threw {g.qb_dropback.mean():.0%} against {g.xpass.mean():.0%} expected. Carries: {', '.join(f'{n} {a:.0f} for {b:.0f}' for n, a, b in c.head(3).itertuples())}. Targets: {', '.join(f'{n} {k}' for n, k in r.head(5).items())}")
    return "\n".join(o)


def step(hist, coming):
    x = frame(hist, coming)
    cut, items = edges(x), json.loads(FILE.read_text())
    tested = test(x, items, cut)
    z, near, guess = similar(x)
    worth = recall_worth(z, guess)
    ids = set(coming["teams"].game_id) if coming is not None else set()
    fits = []
    for q in tested:
        if q["outcome"]:
            k = x.game_id.isin(ids) & x[list(q["when"])].notna().all(axis=1)
            fits += [{"game_id": r.game_id, "team": r.team, "opp": r.opp, "id": q["id"], "verdict": q["verdict"], "use": q["use"], "from": q["game"]} for r in x[k & match(x, q["when"], cut)].itertuples() if "wr1_held" not in q["when"]]
    return {"tested": tested, "fits": fits, "recall_worth": worth, "alike": {f"{z.game_id[i]}|{z.team[i]}": alike(z, near, i, worth) for i in near if z.game_id[i] in ids}}


def report(s, table):
    f = lambda r: "too few" if not r["result"] else f"{r['result'][0]:+.1f} ({r['result'][1]:+.1f} to {r['result'][2]:+.1f}), {r['games']}"
    o = ["## Why were our reads wrong, and does the pattern repeat?", "", "Each question came from a finished game. It is tested on all past games, then matched to the coming ones. Difference from other games, 95% interval, number of team games.", ""]
    t = [q for q in s["tested"] if q["outcome"]]
    o += table(["Question", "From", "2023 to 2025", "2026", "Verdict", "How to use it"], [(q["question"], q["game"], f(q["2023 to 2025"]), f(q["2026"]), q["verdict"], q["use"]) for q in t])
    w = [q for q in s["tested"] if not q["outcome"]]
    o += ["### Still open", "", *[f"- {q['game']}: {q['question']} {q['why']}" for q in w], ""] if w else []
    good = [c for c, v in s["recall_worth"].items() if v["useful"]]
    o += ["### Coming games in a situation we have learned about", ""]
    k = [r for r in s["fits"] if r["verdict"] == "HELD"]
    o += table(["Game", "Team", "Lesson", "Trust it?", "Use"], [(r["game_id"], r["team"], next(q["question"] for q in t if q["id"] == r["id"]), "yes", r["use"]) for r in k]) if k else ["None fits a pattern that held.", ""]
    b = {}
    for r in s["fits"]:
        if r["verdict"] != "HELD":
            b.setdefault(r["id"], []).append(r["team"])
    o += ["Fits a pattern that is not proven, so do not lean on it:", "", *[f"- {next(q['question'] for q in t if q['id'] == i)} {', '.join(v)}." for i, v in b.items()], ""] if b else []
    o += ["### Do the most alike past games predict the next one?", "", (f"Yes for: {'; '.join(OUT[c] for c in good)}." if good else "Not on their own: the 40 most alike games said nothing reliable about pass rate, carries or yards in both seasons. They are shown as background only."), ""]
    if "pass_lean" in good and s["alike"]:
        v = sorted(((k.split("|")[0], a["team"], a["league"]["pass_lean"]) for k, a in s["alike"].items()), key=lambda r: r[2])
        o += ["Points of pass rate against the team's own recent games, from the 40 most alike games. A weak signal: it explains 1 to 4% of what happens, and the judge rejected it as a model input.", ""]
        o += table(["Leans to the run", "", "Leans to the pass", ""], [(a[1], f"{a[2]:+.1f}", c[1], f"{c[2]:+.1f}") for a, c in zip(v[:5], v[::-1][:5])])
    o += table(["Game", "Team", "Its own closest past games"], [(k.split("|")[0], v["team"], "; ".join(v["its_closest"])) for k, v in s["alike"].items()]) if s["alike"] else []
    return o


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Print the facts behind one finished game")
    ap.add_argument("game_id")
    ap.add_argument("--plays", help="nflverse play file, when the game is not in the pinned one yet")
    a = ap.parse_args()
    from engines.intelligence import history as H
    print(autopsy(pd.read_parquet(a.plays) if a.plays else H.load().plays, a.game_id) or "no plays for that game")
