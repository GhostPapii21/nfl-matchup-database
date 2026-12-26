"""The daily loop: grade what we said, ask what we got wrong, test one idea against the champion, project the next games.

    python -m engines.intelligence.brain run [--write] [--ideas 1]

Every step has one job and leaves a file, so a stopped run picks up where it was:
  grade     frozen pregame projections against finished games (the only fully honest score)
  measure   the champion on every past week, each forecast from earlier weeks only
  question  where it misses more than luck explains
  test      the next untested idea in ideas.json. The rule below decides, not the code that proposed it
  project   the coming games, frozen at kickoff

An idea ends ACCEPTED, REJECTED or BLOCKED (an input is missing). When every idea is tested the queue is EXHAUSTED and
says so; it does not retry the same thing. Nothing here places a bet, and projection_ready stays false.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence import availability as V, breakouts as K, history as H, learner as M, line_results as L, reason as R, situations as S
from pregame.sportsbooks import TEAMS

ROOT = H.ROOT
STORE = "research/learning_state/brain"
IDEAS = Path(__file__).with_name("ideas.json")
DEV, CHECK = 2025, 2026
GOAL = 0.02                     # the owner's first target: 2 to 3 cents back on each dollar staked, then higher
CONTRACT = {"beats_champion": "less error than the champion in 2025 (95% sure) and again in 2026 (99% sure)", "honest_range": "the 80% range holds 77 to 85% of results in both seasons",
            "profit": "95% interval of the return above zero, on frozen forecasts, over at least 1,000 picks"}
MIN_EDGE = 0.02                 # the +2% starting point in CLAUDE.md, not tuned
BIG_GAP = .02                   # our chance above what the price needs. Past picks from here up hit 4.9 points less often than we said (H45)
LATE = timedelta(hours=2)       # the return was measured on prices this close to kickoff, so only these count as VALUE
MY_BOOKS = ("fanduel", "draftkings", "betmgm")
NAMES = {"targets": "Targets", "receptions": "Receptions", "rec_yds": "Receiving yards", "carries": "Carries", "rush_yds": "Rushing yards", "rush_rec_yds": "Rush + rec yards", "pass_att": "Pass attempts", "pass_yds": "Passing yards"}


def crps(q, y):
    e = np.asarray(y, float)[:, None] - q
    return 2 * np.maximum(M.U * e, (M.U - 1) * e).mean(1)


def interval(v, games, level=.95, n=2000):
    """Mean and interval, resampling whole games."""
    g = pd.DataFrame({"v": np.asarray(v, float), "g": np.asarray(games)}).groupby("g").v.agg(["sum", "count"]).to_numpy(float)
    i = np.random.default_rng(7).integers(0, len(g), (n, len(g)))
    b = g[i, 0].sum(1) / g[i, 1].sum(1)
    return [round(float(x), 4) for x in (g[:, 0].sum() / g[:, 1].sum(), *np.quantile(b, [(1 - level) / 2, (1 + level) / 2]))]


# -- measure ----------------------------------------------------------------------------------------------------------

def key(cfg, root=ROOT):
    """Changes when the settings, the code or the pinned data change. Then the old score no longer counts."""
    h = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode())
    for f in ("engines/intelligence/learner.py", "engines/intelligence/history.py", "engines/current_inputs.json"):
        h.update((Path(root) / f).read_bytes())
    return h.hexdigest()[:16]


_X = None


def _one(job):
    m, cfg = job
    z = _X[_X.market == m]
    return score(M.walk(z, cfg, M.blocks(_X)), z)


def score(p, x):
    """One row per forecast: how far off, was it inside the range, and the chance of beating the line."""
    q, y = p[M.QC].to_numpy(float), p.actual.to_numpy(float)
    d = p[[*M.KEY, "season", "week", "k", "team", "actual"]].assign(q50=q[:, 49], mean=q.mean(1), crps=crps(q, y), in80=(y >= q[:, 9]) & (y <= q[:, 89]))
    d["error"] = d.crps / d.market.map(M.SCALE)
    d = d.merge(x[[*M.KEY, "pos", "usual", "games", "new_qb", "spread", "snap_trend", "gap", *[c for c in M.GROUPS["book"] if c[0] == "L"]]], on=M.KEY)
    line = np.array([r.get(f"L_{r['market']}", np.nan) for r in d.to_dict("records")], float)
    d["line"], d["p_raw"] = line, [M.p_over(a, b) if b == b else np.nan for a, b in zip(q, line)]
    d["breakout_chance"] = [float((a >= max(1.5 * u, 60)).mean()) if m in ("rec_yds", "rush_yds") else np.nan for a, u, m in zip(q, d.usual, d.market)]
    return d.drop(columns=[c for c in M.GROUPS["book"] if c[0] == "L"])


def measure(x, cfg, root=ROOT, write=False, jobs=None):
    """Scores for one set of settings, reused from disk when nothing changed."""
    global _X
    f = Path(root) / STORE / "scores" / f"{key(cfg, root)}.csv.gz"
    if f.is_file():
        return pd.read_csv(f)
    _X = x
    work, jobs = [(m, cfg) for m in M.STAT], jobs or min(4, os.cpu_count() or 1)
    if jobs == 1:                                       # the 2 GB production machine
        d = pd.concat(map(_one, work), ignore_index=True)
    else:
        os.environ.setdefault("OMP_NUM_THREADS", "1")    # one thread a process: more fight over the cores, and 40 seconds becomes ten minutes
        with ProcessPoolExecutor(jobs) as ex:
            d = pd.concat(ex.map(_one, work), ignore_index=True)
    d = d.round(4)
    if write:
        L._write_csv(d, f)
    return d


def accuracy(d):
    y = d.season == CHECK
    r = {"seasons": {str(s): {"forecasts": len(g), "range_holds": round(float(g.in80.mean()), 3)} for s, g in d.groupby("season")},
         "markets": {m: {"forecasts": len(g), "average_miss": round(float((g.actual - g.q50).abs().mean()), 2), "last_8_games_average_miss": round(float((g.actual - g.usual).abs().mean()), 2)} for m, g in d[y].groupby("market")}}
    z = d[d.market.isin(["rec_yds", "rush_yds"]) & y & d.breakout_chance.notna()]
    hit, top = z.actual >= np.maximum(1.5 * z.usual, 60), z.breakout_chance >= z.breakout_chance.quantile(.9)
    r["breakouts"] = {"how_often": round(float(hit.mean()), 3), "our_top_tenth": round(float(hit[top].mean()), 3), "we_said": round(float(z.breakout_chance[top].mean()), 3)}
    return r


# -- profit -----------------------------------------------------------------------------------------------------------

def priced(d, results):
    """Forecasts with a real price, and our corrected chance for each week learned from earlier weeks only."""
    p = d[d.p_raw.notna()].drop(columns=["line", "actual", "season", "week", "team", "pos"]).merge(results, on=M.KEY)
    p = p[p.result != "PUSH"].sort_values("k", kind="stable")
    out = [z.assign(p=M.chance(M.fit_chance(old), z.fair_over, z.p_raw)) for k, z in p.groupby("k") for old in [p[p.k < k]] if len(old) >= 900]
    p = pd.concat(out, ignore_index=True)
    a, b = L.prob(p.over), L.prob(p.under)
    over = p.p / a >= (1 - p.p) / b
    p["side"], p["needs"], p["said"] = np.where(over, "OVER", "UNDER"), np.where(over, a, b), np.where(over, p.p, 1 - p.p)
    p["won"] = p.side == p.result
    p["edge"], p["ret"] = p.said / p.needs - 1, np.where(p.won, 1 / p.needs - 1, -1.0)
    return p


def profit(p, kicks=None):
    def row(z):
        return {"picks": len(z), "said": round(float(z.said.mean()), 3), "hit": round(float(z.won.mean()), 3), "price_needs": round(float(z.needs.mean()), 3), "overs": round(float((z.side == "OVER").mean()), 3),
                "return": interval(z.ret, z.game_id)} if len(z) > 20 else {"picks": len(z)}
    pick = p[p.edge >= MIN_EDGE]
    y = (p.result == "OVER") * 1.0
    return {"rule": f"our chance beats the price by {MIN_EDGE:.0%} or more, one book, last saved price before kickoff", **{str(s): row(z) for s, z in pick.groupby("season")}, "together": row(pick), "by_price_time": by_time(pick, kicks, row),
            "by_market": {m: row(z) for m, z in pick.groupby("market")}, "chance_error_minus_book": interval((p.p - y) ** 2 - (p.fair_over - y) ** 2, p.game_id)}


def by_time(pick, kicks, row):
    """The same picks split by how close to kickoff the price was."""
    if not kicks:
        return {}
    k = pick[pick.game_id.isin(kicks)]
    late = pd.to_datetime(k.game_id.map(kicks), utc=True) - pd.to_datetime(k.snapshot_utc, utc=True, format="ISO8601") <= LATE
    return {"last two hours": row(k[late]), "earlier": row(k[~late])}


# -- question ---------------------------------------------------------------------------------------------------------

def questions(d, top=5):
    """Groups of forecasts that lean one way or miss more than the rest in both seasons. These are the next things to fix."""
    r = d.assign(lean=(d["mean"] - d.actual) / d.market.map(M.SCALE))
    cut = {"few games played (under 6)": r.games < 6, "new starting quarterback": r.new_qb == 1, "back after missing time": (r.gap > 1) & (r.gap < 80), "snaps rising": r.snap_trend > .12, "snaps falling": r.snap_trend < -.12,
           "big favorite": r.spread >= 6.5, "big underdog": r.spread <= -6.5, "late season (week 13 on)": r.week >= 13, **{f"{NAMES[m].lower()}, {p}": (r.market == m) & (r.pos == p) for m in M.STAT for p in ("QB", "RB", "WR", "TE")}}
    out = []
    for name, k in cut.items():
        a, b = r[k & (r.season == DEV)], r[k & (r.season == CHECK)]
        if min(len(a), len(b)) < 100:
            continue
        la, lb = interval(a.lean, a.game_id), interval(b.lean, b.game_id)
        lean = min(abs(la[0]), abs(lb[0])) if la[0] * lb[0] > 0 and (lb[1] > 0 or lb[2] < 0) else 0.0
        worse = min(a.error.mean() / r[r.season == DEV].error.mean(), b.error.mean() / r[r.season == CHECK].error.mean()) - 1
        out.append({"where": name, "forecasts": len(a) + len(b), "lean": round(float(np.sign(lb[0]) * lean), 3), "error_against_average": round(float(worse), 3)})
    out.sort(key=lambda o: -abs(o["lean"]))
    return [o | {"question": f"Why do we project {o['where']} too {'high' if o['lean'] > 0 else 'low'}?"} for o in out if abs(o["lean"]) >= .02][:top]


# -- test one idea ----------------------------------------------------------------------------------------------------

def apply(cfg, change):
    c = json.loads(json.dumps(cfg))
    c["groups"] = [g for g in c["groups"] if g not in change.get("drop", [])] + [g for g in change.get("add", []) if g not in c["groups"]]
    return c | change.get("set", {})


def judge(champion, idea):
    """The contract, checked on the same forecasts. The caller cannot argue with it."""
    m = champion[[*M.KEY, "season", "error"]].merge(idea[[*M.KEY, "error", "in80"]], on=M.KEY, suffixes=("", "_new"))
    gain = (m.error - m.error_new) / m.error.mean()
    dev, chk = m.season == DEV, m.season == CHECK
    a, b = interval(gain[dev], m.game_id[dev]), interval(gain[chk], m.game_id[chk], .99)
    hold = [round(float(m.in80[k].mean()), 3) for k in (dev, chk)]
    why = [t for ok, t in ((len(m) >= .98 * len(champion), "it does not forecast the same players"), (a[1] > 0, "no clear gain in 2025"), (b[1] > 0, "no clear gain in 2026"), (all(.77 <= h <= .85 for h in hold), "its range is not honest")) if not ok]
    return {"gain_2025": a, "gain_2026_99": b, "range_holds": hold, "verdict": "REJECTED" if why else "ACCEPTED", "why": why or ["beats the champion in both seasons"]}


def test_next(x, state, champion_scores, root=ROOT, write=False, limit=1, ideas=None, jobs=None, results=None):
    done = {(t["name"], t["against"]) for t in state["tests"]}
    for idea in ideas if ideas is not None else json.loads(IDEAS.read_text()):
        if limit <= 0:
            break
        base = state["champion"]
        if (idea["name"], key(base["settings"], root)) in done:
            continue
        cfg = apply(base["settings"], idea["change"])
        t = {"name": idea["name"], "question": idea["question"], "against": key(base["settings"], root), "at": _now()}
        try:
            missing = [g for g in cfg["groups"] if g not in M.GROUPS or not set(M.GROUPS[g]) <= set(x.columns)]
            if missing:
                t |= {"verdict": "BLOCKED", "why": [f"no data for {', '.join(missing)}"]}
            else:
                s = measure(x, cfg, root, jobs=jobs)
                t |= judge(champion_scores, s) | ({"return_together": profit(priced(s, results))["together"].get("return")} if results is not None else {})
                if t["verdict"] == "ACCEPTED":
                    state["champion"] = {"name": idea["name"], "settings": cfg, "since": t["at"], "replaced": base["name"]}
                    champion_scores = s
                    if write:
                        L._write_csv(s, Path(root) / STORE / "scores" / f"{key(cfg, root)}.csv.gz")
        finally:
            if "verdict" in t:
                state["tests"].append(t)
        limit -= 1
    return champion_scores


# -- project ----------------------------------------------------------------------------------------------------------

def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def board(game, root=ROOT):
    f = Path(root) / f"dashboard/data/{game}.json"
    return json.loads(f.read_text()) if f.is_file() else None


def game_line(game, b, root=ROOT):
    """(home team favored by, total): FanDuel's main line when it was saved after the board, else the board's. Points and script rest on this, so an old one skews every player."""
    old = -float(b["market"]["home_spread"]), float(b["market"]["total"])
    f = Path(root) / f"pregame/direct_lines/{game}.json"
    d = json.loads(f.read_text()) if f.is_file() else {}
    made = b.get("generated_utc") or b["market"].get("retrieved_utc")
    if not d.get("retrieved_utc") or made and d["retrieved_utc"] <= made:
        return old

    def main(market, one, two, same):
        """FanDuel lists its main number before the alternates, so the first evenly priced pair is it."""
        v = {}
        for r in d.get("rows", []):
            if r["book"] == "fanduel" and r["market"] == market and not r.get("player"):
                v.setdefault((r["side"], r["line"]), float(r["american"]))
        needs = lambda a: -a / (100 - a) if a < 0 else 100 / (100 + a)
        return next((x for s, x in v if s == one and (o := v.get((two, x if same else -x))) and abs(needs(v[s, x]) - needs(o)) < .1), None)

    home, away = (next((r["side"] for r in d["rows"] if r["market"] == "spread" and str(r["side"]).split()[-1] == TEAMS[t]), None) for t in reversed(game.split("_")[2:]))
    s, t = main("spread", home, away, False), main("total", "Over", "Under", True)
    return (old[0] if s is None else -s, old[1] if t is None else t)


def no_line(hist, lines, game, team, who, season):
    """Regulars without a single line although four or more teammates have one. At closing they played 9% of the time in 2026 (n=172) and 17% in 2025 (n=212)."""
    lined = set(lines[(lines.game_id == game) & (lines.team == team)].player_id.dropna())
    if len(lined) < 4:
        return set()
    p = hist.players[(hist.players.season == season) & (hist.players.team == team)]
    p = p[p.week.isin(sorted(p.week.unique())[-3:])].groupby("player_id")[["carries", "targets"]].mean()
    return (set(p.index[(p.carries >= 7) | (p.targets >= 5)]) & set(who)) - lined


def regulars(hist, team, season):
    """Averaged 7 carries or 5 targets in the team's last three games he played, or threw 10 passes."""
    p = hist.players[(hist.players.season == season) & (hist.players.team == team)]
    p = p[p.week.isin(sorted(p.week.unique())[-3:])].groupby("player_id")[["carries", "targets", "pass_att"]].mean()
    return set(p.index[(p.carries >= 7) | (p.targets >= 5) | (p.pass_att >= 10)])


def coming_games(hist, kicks, ids, lines, snap, root=ROOT, now=None, days=7, avail=None):
    """Teams, likely players and quarterbacks for games that have not kicked off. A game without a board or line is named, not guessed."""
    now = now or datetime.now(timezone.utc)
    teams, players, qbs, skipped, notes, wait, since = [], [], {}, {}, {}, set(), {}
    pin = json.loads((Path(root) / "engines/current_inputs.json").read_text())["inputs"]["roster_2026"]["path"]
    name = pd.read_parquet(Path(root) / pin, columns=["gsis_id", "full_name"]).dropna().drop_duplicates("gsis_id", keep="last").set_index("gsis_id").full_name.to_dict()
    for g, ko in sorted(kicks.items()):
        t = datetime.fromisoformat(ko.replace("Z", "+00:00"))
        if not now < t or (t - now).days >= days:
            continue
        b = board(g, root)
        if not b or (b.get("market") or {}).get("home_spread") is None or b["market"].get("total") is None:
            skipped[g] = "no board, spread or total"
            continue
        season, week, away, home = int(g[:4]), int(g[5:7]), *g.split("_")[2:]
        (margin, points), listed = game_line(g, b, root), (b["game"].get("listed_qbs") or {})
        ev = Path(root) / f"pregame/qb_evidence/{g}.json"
        ev = (json.loads(ev.read_text()).get("team_qbs") or {}) if ev.is_file() else {}
        for tm, opp, s in ((home, away, 1), (away, home, -1)):
            side = next((v for k, v in b["sides"].items() if k.startswith(f"{tm}_vs_")), {})
            say = lambda text: notes.setdefault(g, []).append(f"{tm}: {text}")
            lined = set(lines[(lines.game_id == g) & (lines.team == tm)].player_id.dropna())
            mine = snap[(snap.team == tm) & (snap.season == season)]
            recent = set(mine[mine.week.isin(sorted(mine.week.unique())[-3:])].player_id) & {i for (y, q, _), i in ids.items() if y == season and q == tm}
            live, soon = (avail or {}).get(tm), t - now <= timedelta(hours=36)
            if live:
                who_is, st = live["players"], {i: p["status"] for i, p in live["players"].items()}
                gone = {i for i in recent | lined if st.get(i) == "OUT" or i not in st or (st[i] == "SQUAD" and i not in lined)}
                hurt = {i for i, v in st.items() if v in ("QUESTIONABLE", "CHECK")}
                recent |= {v[0] for k, v in live["order"].items() if v and k != "qb"} & set(hist.players.player_id)          # a starter back from injury
                lost = sorted(i for i in regulars(hist, tm, season) & gone)
                if lost:
                    say("out: " + "; ".join(f"{name.get(i, i)} ({who_is[i]['why'] if i in who_is else 'no longer on the roster'})" for i in lost))
                for i in sorted(gone & lined):
                    say(f"{name.get(i, i)} still has a betting line but is out, so the saved prices are older than the news. This team's picks wait for new prices")
                    wait.add((g, tm))
                new = max((datetime.fromisoformat(who_is[i]["since"].replace("Z", "+00:00")) for i in regulars(hist, tm, season) & gone if who_is.get(i, {}).get("since")), default=None)
                if new:
                    since[g, tm] = new
                if avail.get("blind"):
                    say(f"injury news is not reliable right now ({avail['blind']}). This team's picks wait")
                    wait.add((g, tm))
                if not live["order"]:
                    say("the depth chart could not be read. This team's picks wait")
                    wait.add((g, tm))
                for i in sorted((lined - gone) & {i for i, v in st.items() if v == "SQUAD"}):
                    say(f"{name.get(i, i)} is on the practice squad but has a betting line, so he may be called up. This team's picks wait until that is settled")
                    wait.add((g, tm))
                for i in sorted(regulars(hist, tm, season) & hurt - gone):
                    p = who_is[i]
                    say(f"{name.get(i, i)} is {'questionable' if p['status'] == 'QUESTIONABLE' else 'unclear'} ({p['why']})" + (f", players like this suit up {p['plays']:.0%} of the time" if "plays" in p else ""))
                    if p["status"] == "CHECK" or p.get("plays", 1) < .6:
                        wait.add((g, tm))
            else:
                out = {L._norm(i["player"]) for i in side.get("offense_injuries") or [] if (i.get("status_level") or 0) >= 3}
                gone = {ids.get((season, tm, n)) for n in out}
                hurt = {ids.get((season, tm, L._norm(i["player"]))) for i in side.get("offense_injuries") or [] if (i.get("status_level") or 0) >= 2}
                say("live roster and injury sources could not be read, so this rests on the board. Its picks wait")
                wait.add((g, tm))
            absent = no_line(hist, lines, g, tm, recent - gone, season)
            sit = absent & hurt
            gone |= sit
            if sit:
                say(f"left out {', '.join(sorted(name.get(i, i) for i in sit))} (questionable, and no line anywhere while teammates have lines)")
            if absent and not soon or absent - sit:                          # a line can still appear
                wait.add((g, tm))
            if absent - sit:
                say(f"no line yet for {', '.join(sorted(name.get(i, i) for i in absent - sit))}. This team's picks wait until that is settled")
            qb, listed_id = (ev.get(tm) or {}).get("player_id"), ids.get((season, tm, L._norm(listed.get(tm))))
            if live:
                can = [i for i in (qb, live["qb"], listed_id) if i and st.get(i) in ("ACTIVE", "QUESTIONABLE", "CHECK")]
                pick = live["qb"] if live["agree"] and live["qb"] else next(iter(can), None)
                paid = {i for i in lined if hist.pos.get(i) == "QB"} - {i for i, v in st.items() if v == "OUT"}
                if not live["named"] and paid and pick not in paid:
                    say(f"{name.get(pick, pick)} leads the depth chart but the books have a line on {', '.join(sorted(name.get(i, i) for i in paid))}. We use the books' man, and this team's picks wait for a team announcement")
                    pick = sorted(paid)[0]
                    wait.add((g, tm))
                elif not live["agree"]:
                    say("no second source confirms the quarterback. This team's picks wait")
                    wait.add((g, tm))
                if qb and pick != qb:
                    say(f"our dated report named {name.get(qb, qb)} at quarterback, the current depth charts name {name.get(pick, pick)}")
                qb = pick
            else:
                qb = qb or (listed_id if listed_id not in gone else None)
            passers = [i for i in recent | lined if hist.pos.get(i) == "QB"]
            who = ((recent - gone) | (lined - gone)) - set(passers) | ({qb} if qb else set())
            if not qb:
                say("quarterback unknown")
                wait.add((g, tm))
            elif listed.get(tm) and listed_id != qb:
                say(f"the schedule feed lists {listed[tm]}. We use {name.get(qb, qb)}")
            qbs[g, tm] = qb
            teams.append(dict(game_id=g, season=season, week=week, team=tm, opp=opp, home=tm == home, spread=s * margin, total=points, indoor=(b["game"].get("roof") in ("dome", "closed")), tgt=0, car=0))
            players += [dict(game_id=g, team=tm, player_id=i) for i in who]
    c = None if not teams else {"teams": pd.DataFrame(teams), "players": pd.DataFrame(players), "qbs": {k: v for k, v in qbs.items() if v}, "wait": wait, "names": name, "since": since}
    return c, skipped, notes


def best_prices(quotes, ids, teams):
    """Best price for the same number at the owner's books, from the newest file of each game."""
    q = quotes[quotes.book.isin(MY_BOOKS) & quotes.selection.isin(["over", "under"])]
    if not len(q):
        return {}
    q = q[q.snapshot_utc == q.groupby("game_id").snapshot_utc.transform("max")].assign(market=lambda d: d.market.str.replace("player_", "", regex=False).map(L.MARKETS))
    q = L.match(q, teams, ids).dropna(subset=["player_id"]).sort_values("american", ascending=False)
    return {(r.game_id, r.player_id, r.market, float(r.line), r.selection.upper()): (int(r.american), r.book) for r in q.drop_duplicates(["game_id", "player_id", "market", "line", "selection"]).itertuples()}


def reasons(r):
    """What the model saw, in words. These describe inputs that were tested as groups; they are not separate proof."""
    vol = "carries" if r["market"] in ("rush_yds", "carries") else "pass_att" if r["market"][:4] == "pass" else "targets"
    o = [f"usual {r[f'{vol}_e8']:.1f} {'passes' if vol == 'pass_att' else vol}, lately {r[f'{vol}_e2']:.1f}"]
    if vol != "pass_att" and r["snap_trend"] == r["snap_trend"] and abs(r["snap_trend"]) >= .08:
        o.append(f"snap share {'up' if r['snap_trend'] > 0 else 'down'} {abs(r['snap_trend']) * 100:.0f} points last game")
    c = "cs_e8" if vol == "carries" else "ts_e8"
    if vol != "pass_att" and r[f"sum_{c}"] < .8:
        o.append(f"teammates who had {100 * (1 - r[f'sum_{c}']):.0f}% of the {vol} are out or new")
    o.append(f"team is {'favored by' if r['spread'] > 0 else 'an underdog by'} {abs(r['spread']):g}, expected to score {r['pts']:.0f}")
    if r["new_qb"] == 1:
        o.append("different starting quarterback than last game")
    return o


def read(edge, team, price_time, coming):
    """PASS, WAIT (something is unsettled or the price is older than the news), EARLY (price not from the last two hours) or VALUE. `alarm` may turn the last two into CHECK."""
    at = datetime.fromisoformat(price_time.replace("Z", "+00:00"))
    if edge < MIN_EDGE:
        return "PASS"
    if team in coming["wait"] or (team in coming["since"] and at < coming["since"][team]):
        return "WAIT"
    return "VALUE" if datetime.fromisoformat(coming["kicks"][team[0]].replace("Z", "+00:00")) - at <= LATE else "EARLY"


def role_questions(r):
    """What changed about his job."""
    vol = "carries" if r["market"] in ("rush_yds", "carries") else "pass_att" if r["market"][:4] == "pass" else "targets"
    o = []
    if r["new_qb"] == 1:
        o.append("different starting quarterback than last game")
    if r["games"] < 4:
        o.append(f"only {r['games']:.0f} earlier games to learn from")
    if vol != "pass_att" and r["snap_trend"] == r["snap_trend"] and abs(r["snap_trend"]) >= .08:
        o.append(f"snap share {'up' if r['snap_trend'] > 0 else 'down'} {abs(r['snap_trend']) * 100:.0f} points last game")
    if vol != "pass_att" and r[f"sum_{'cs_e8' if vol == 'carries' else 'ts_e8'}"] < .8:
        o.append("teammates who had a big share of the work are out or new")
    return o


def news_questions(r, qb, first, again, problem=None):
    """What the second reading of the injury news says about one pick. `first` and `again` are the team's rows from `availability.resolve`."""
    if problem or not again:
        return [f"the second injury check could not be read ({problem or 'no roster'})"]
    say = {"QUESTIONABLE": "questionable", "CHECK": "unclear", "OUT": "out", "SQUAD": "on the practice squad"}
    men, o = again["players"], []
    p = men.get(r["player_id"])
    if not p or p["status"] != "ACTIVE":
        o.append(f"he is {say.get(p['status'], p['status'])} ({p['why']})" if p else "he is no longer on the roster")
    if not again["agree"]:
        o.append("no second source confirms the quarterback")
    elif again["qb"] != qb:
        o.append("the quarterback is not the one we projected")
    elif r["player_id"] != qb and men.get(qb, {}).get("status") != "ACTIVE":
        o.append("his quarterback is not certain to play")
    was = (first or {}).get("players", {})
    new = sorted(v["player"] for i, v in men.items() if i != r["player_id"] and i in was and was[i]["status"] != v["status"] and v["pos"] in ("QB", "RB", "WR", "TE"))
    return o + ([f"status changed during this run: {', '.join(new)}"] if new else [])


def alarm(rows, coming, first=None, second=None):
    """Big-gap alarm. A pick far from the price is read again before it may be called value: his health and his quarterback.
    An open question turns it into CHECK. A role change is only shown: past big-gap picks with one hit 54.3% (446), those without 51.2% (240), so it does not mark the bad ones. `second(teams)` reads the news again and returns (teams, problem)."""
    big = [r for r in rows if r.get("read") in ("VALUE", "EARLY") and r["gap"] >= BIG_GAP]
    if not big:
        return rows
    try:
        again, problem = second({r["team"] for r in big}) if second else ({}, "not read")
    except Exception as exc:                                                              # noqa: BLE001  a failed check holds the pick, it does not pass it
        again, problem = {}, type(exc).__name__
    for r in big:
        r["alarm"] = news_questions(r, coming["qbs"].get((r["game_id"], r["team"])), (first or {}).get(r["team"]), again.get(r["team"]), problem)
        if r["alarm"]:
            r["read"] = "CHECK"
    return rows


def project(x, coming, cfg, weights, lines, prices):
    ids = set(coming["teams"].game_id)
    now, out = x[x.game_id.isin(ids)], []
    for m in M.STAT:
        tr, te = x[(x.market == m) & ~x.game_id.isin(ids) & (x.k >= cfg["since"] * 100)], now[now.market == m]
        if len(te):
            f = M.forecast(cfg, tr[tr.k < te.k.min()], te)
            out.append(f.merge(te.drop(columns=[c for c in f if c in te and c not in M.KEY]), on=M.KEY))
    ln = lines.dropna(subset=["player_id"]).drop_duplicates(M.KEY).set_index(M.KEY)
    names, rows = ln.reset_index().drop_duplicates("player_id").set_index("player_id").player.to_dict(), []
    for r in pd.concat(out, ignore_index=True).to_dict("records"):
        q = np.array([r[c] for c in M.QC])
        o = {"game_id": r["game_id"], "player_id": r["player_id"], "player": names.get(r["player_id"]) or coming["names"].get(r["player_id"]), "team": r["team"], "pos": r["pos"], "market": r["market"], "usual": round(r["usual"], 1),
             "projection": round(q[49], 1), "low": round(q[9], 1), "high": round(q[89], 1), "three_in_four": round(q[24], 1), "why": reasons(r), "role": role_questions(r), "facts": {c: None if r[c] != r[c] else round(float(r[c]), 3) for c in ("new_qb", "games", "gap", "snap_trend", "spread")}, "q": [round(float(v), 1) for v in q[4:95:5]]}
        if r["market"] in ("rec_yds", "rush_yds"):
            bar = max(1.5 * r["usual"], 60)
            o |= {"breakout_is": round(bar), "breakout_chance": round(float((q >= bar).mean()), 2)}
        k = (r["game_id"], r["player_id"], r["market"])
        if k in ln.index:
            z = ln.loc[k]
            p = float(M.chance(weights, z.fair, M.p_over(q, z.line)))
            quote = {s: prices.get((*k, float(z.line), s)) or (int(z[s.lower()]), z.book) for s in ("OVER", "UNDER")}
            need = {s: float(L.prob(v[0])) for s, v in quote.items()}
            side = "OVER" if p / need["OVER"] >= (1 - p) / need["UNDER"] else "UNDER"
            said = p if side == "OVER" else 1 - p
            if "breakout_is" in o:
                o["line_jump"] = bool(z.line >= K.JUMP * r["usual"])
            o |= {"line": float(z.line), "chance_over": round(p, 3), "side": side, "chance": round(said, 3), "price": quote[side][0], "book": quote[side][1], "price_needs": round(need[side], 3), "edge": round(said / need[side] - 1, 3), "gap": round(said - need[side], 4),
                  "price_time": z.snapshot_utc, "read": read(said / need[side] - 1, (r["game_id"], r["team"]), z.snapshot_utc, coming)}
        rows.append(o)
    return rows


def freeze(rows, coming, notes, name, kicks, root=ROOT, now=None):
    """One file per game. It may be refreshed until kickoff and never after."""
    now, saved = now or datetime.now(timezone.utc), []
    for g in sorted(set(coming["teams"].game_id)):
        if now >= datetime.fromisoformat(kicks[g].replace("Z", "+00:00")):
            continue
        f = Path(root) / STORE / "frozen" / f"{g}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"schema": "ghost6-brain-projection/1", "game_id": g, "made_at": now.isoformat(timespec="seconds"), "kickoff_utc": kicks[g], "champion": name, "model": M.VERSION, "projection_ready": False,
                                 "notes": notes.get(g, []), "players": [r for r in rows if r["game_id"] == g]}, indent=1) + "\n")
        saved.append(g)
    return saved


def grade(hist, snap, root=ROOT):
    """Frozen projections against finished games. A player who did not play is left out, as a book would void him."""
    rows, played = [], set(zip(snap.game_id, snap.player_id)) | set(zip(hist.players.game_id, hist.players.player_id))
    truth, done = hist.players.set_index(["game_id", "player_id"]), set(hist.teams.game_id)
    for f in sorted((Path(root) / STORE / "frozen").glob("*.json")):
        d = json.loads(f.read_text())
        off = None if d["game_id"] in done else R.book(d["game_id"], root)          # the official game book, until the play data has the game
        if (d["game_id"] not in done and off is None) or d["made_at"] >= d["kickoff_utc"].replace("Z", "+00:00"):
            continue
        for r in d["players"]:
            k = (d["game_id"], r["player_id"])
            b = off.get((r["team"], R.short(r["player"]))) if off and r["player"] else None
            if b is not None or (off is None and k in played):
                y = b[r["market"]] if b else float(truth.loc[k, r["market"]]) if k in truth.index else 0.0
                won = None if r.get("line") is None or y == r["line"] else bool((y > r["line"]) == (r["side"] == "OVER"))
                rows.append({**{c: r.get(c) for c in ("game_id", "player_id", "player", "market", "projection", "usual", "low", "high", "line", "side", "chance", "price_needs", "edge", "gap", "read", "breakout_chance")}, "actual": y, "won": won, "kickoff_utc": d["kickoff_utc"], "source": "game book" if off else "play data", "doubted": (r.get("doubt") or {}).get("level"), "facts": R.facts(r), "leaned": d["champion"] == "rush_line_lean",
                             "right": None if r.get("line") is None or y == r["line"] or r["projection"] == r["line"] else bool((y > r["line"]) == (r["projection"] > r["line"]))})
    if not rows:
        return {"games": 0, "note": "no frozen game has finished yet"}, []
    d = pd.DataFrame(rows)
    v = d[(d.read == "VALUE") & d.won.notna()]
    early = d[(d.read == "EARLY") & d.won.notna()]
    held = d[(d.read == "CHECK") & d.won.notna()]
    clean = d[d.read.isin(["VALUE", "EARLY"]) & (d.gap.astype(float) >= BIG_GAP) & d.won.notna()]
    ret = np.where(v.won == True, 1 / v.price_needs.astype(float) - 1, -1.0)                                                 # noqa: E712
    return {"games": int(d.game_id.nunique()), "forecasts": len(d), "range_holds": round(float(((d.actual >= d.low) & (d.actual <= d.high)).mean()), 3),
            "average_miss": {m: round(float((g.actual - g.projection).abs().mean()), 2) for m, g in d.groupby("market")},
            "early_picks": len(early), "early_hit": round(float((early.won == True).mean()), 3) if len(early) else None,                     # noqa: E712
            "held_by_alarm": len(held), "held_hit": round(float((held.won == True).mean()), 3) if len(held) else None, "held_said": round(float(held.chance.mean()), 3) if len(held) else None,                     # noqa: E712
            "big_gap_passed": len(clean), "passed_hit": round(float((clean.won == True).mean()), 3) if len(clean) else None,                     # noqa: E712
            "value_picks": len(v), "hit": round(float((v.won == True).mean()), 3) if len(v) else None, "said": round(float(v.chance.mean()), 3) if len(v) else None,                     # noqa: E712
            "return": interval(ret, v.game_id) if len(v) > 20 else None}, rows


# -- report -----------------------------------------------------------------------------------------------------------

def _pct(v):
    return "n/a" if v is None else f"{100 * v:.1f}%"


def report(state, rows):
    a, p, f = state["accuracy"], state["profit"], state["forward"]
    t = p["together"]
    proven = f.get("return") and f["return"][1] > 0 and f["value_picks"] >= 1000
    o = ["# Daily model report", "", f"Built {state['at']} by `python -m engines.intelligence.brain run`. Champion: **{state['champion']['name']}**. Research only: it recommends nothing for real money and places no bets.", "",
         "## Is it accurate?", "", f"Past weeks, each forecast from earlier weeks only. The 80% range held {_pct(a['seasons'][str(CHECK)]['range_holds'])} of the time in {CHECK}.", ""]
    o += L._table(["2026", "Average miss", "Using his usual game", "Forecasts"], [(NAMES[m], v["average_miss"], v["last_8_games_average_miss"], f"{v['forecasts']:,}") for m, v in a["markets"].items()])
    b = a["breakouts"]
    o += [f"Breakouts (half again his usual and 60 yards or more) happen {_pct(b['how_often'])} of the time. Our top tenth broke out {_pct(b['our_top_tenth'])}; we said {_pct(b['we_said'])}.", "", "## Is it profitable?", "", f"Goal: a return of {GOAL:.0%} to 3%, then higher.", "",
          "**Proven on frozen forecasts.**" if proven else "**Not proven yet.**", "", f"Rule: {p['rule']}.", ""]
    o += L._table(["", "Picks", "We said", "Hit", "Price needs", "Return (95% interval)"], [(n, f"{r['picks']:,}", _pct(r.get("said")), _pct(r.get("hit")), _pct(r.get("price_needs")), f"{_pct(r['return'][0])} ({_pct(r['return'][1])} to {_pct(r['return'][2])})" if r.get("return") else "too few")
                                                                                             for n, r in ((s, p[s]) for s in (str(DEV), str(CHECK), "together") if s in p)])
    o += [f"{_pct(t.get('overs'))} of these picks are overs. Frozen before kickoff and graded since: {f.get('value_picks', 0)} picks in {f['games']} games" + (f", hit {_pct(f['hit'])}." if f.get("hit") is not None else "."), "", "## What are we getting wrong?", ""]
    o += [f"- {q['question']} (leans {abs(q['lean']):.2f} of a typical miss, {q['forecasts']:,} forecasts)" for q in state["questions"]] or ["- Nothing leans the same way in both seasons."]
    o += ["", *(R.report(state["reason"], rows, L._table) if state.get("reason") else []), *(S.report(state["situations"], L._table) if state.get("situations") else []), "", "## Ideas tested", ""]
    o += L._table(["Idea", "Question", "2025", "2026", "Verdict"], [(q["name"], q["question"], _pct(q["gain_2025"][0]) if "gain_2025" in q else "", _pct(q["gain_2026_99"][0]) if "gain_2026_99" in q else "", f"{q['verdict']}: {'; '.join(q['why'])}") for q in state["tests"][-20:]]) if state["tests"] else ["None yet.", ""]
    o += [f"Left to test: {state['ideas_left']}." if state["ideas_left"] else "EXHAUSTED: every idea in the list has been tested. New ones are needed.", "", "## Coming games", "", f"Player status read {state['news']['at']} from ESPN, NFL.com, CBS and Sleeper for {state['news']['teams']} teams." + (f" Could not read: {', '.join(state['news']['problems'])}." if state["news"]["problems"] else "") if state.get("news") else "Player status comes from the boards.", ""]
    o += [f"- {g}: {n}" for g, v in sorted({**state["notes"], **{g: [n] for g, n in state["skipped"].items()}}.items()) for n in v]
    v = sorted((r for r in rows if r.get("read") in ("VALUE", "EARLY") and r["player"]), key=lambda r: -r["edge"])[:20]
    o += ["", "### Where our number and the price disagree most", "", "EARLY picks use a price from more than two hours before kickoff. Nothing shows an edge that early, so treat them as a watch list.", ""]
    o += L._table(["Read", "Player", "Pick", "Projection (80% range)", "Chance", "Price", "Needs", "Why"], [(r["read"], f"{r['player']} ({r['team']})", f"{r['side'].lower()} {r['line']:g} {NAMES[r['market']].lower()}", f"{r['projection']:g} ({r['low']:g} to {r['high']:g})", _pct(r["chance"]), f"{r['price']:+d} {r['book']}", _pct(r["price_needs"]), "; ".join(r["why"])) for r in v]) if v else ["None.", ""]
    h = sorted((r for r in rows if r.get("alarm") is not None and r["player"]), key=lambda r: -r["gap"])
    o += ["### Big-gap alarm", "", f"Picks {BIG_GAP * 100:.0f} points or more from the price are checked a second time for injury and quarterback news. CHECK means a question is open, so it is not a pick. Passing the check does not make a pick good: past picks this far from the price hit 53% when we said 57%. Role changes are shown but have not marked the bad ones.", ""]
    o += L._table(["Result", "Player", "Pick", "Gap", "News", "Role"], [(r["read"] if r["alarm"] else f"{r['read']}, checked", f"{r['player']} ({r['team']})", f"{r['side'].lower()} {r['line']:g} {NAMES[r['market']].lower()}", f"{r['gap'] * 100:.1f} points", "; ".join(r["alarm"]) or "nothing open", "; ".join(r["role"]) or "no change") for r in h]) if h else ["Did not go off.", ""]
    u = sorted((r for r in rows if r.get("breakout_chance") and r["player"]), key=lambda r: -r.get("breakout_shown", r["breakout_chance"]))[:15]
    o += ["### Most likely breakouts", ""]
    o += L._table(["Player", "Breakout means", "Chance", "Projection", "Why"], [(f"{r['player']} ({r['team']})", f"{r['breakout_is']}+ {NAMES[r['market']].lower()}", _pct(r.get("breakout_shown", r["breakout_chance"])), f"{r['projection']:g}", "; ".join(r["why"])) for r in u]) if u else ["None.", ""]
    k = state.get("breakout_types") or {}
    if k:
        o += ["Which types of player we read well, every call of 20% or more since 2025. A weak type fell short of what we said in both seasons, so it is shown no higher than its own hit rate, and its middle projection is the number to use.", ""]
        o += L._table(["Type", "Broke out", "2025, hit / said", "2026, hit / said", "At 39% or more", "Treated as"], [(n, f"{v['hit']} of {v['calls']}", *[f"{_pct(v['seasons'][y][1])} / {_pct(v['seasons'][y][2])}" if y in v["seasons"] else "" for y in ("2025", "2026")], f"{v['hit_39']} of {v['calls_39']}", f"weak, {_pct(v['most'])} at most" if v["weak"] else "as said") for n, v in sorted(k.items(), key=lambda q: -q[1]["hit"] / q[1]["calls"])])
    j = sorted((r for r in rows if r.get("line_jump") and r["player"]), key=lambda r: -r["breakout_chance"])
    o += ["### The line jumped", "", f"The book's line is at least {K.JUMP:g} times the player's usual. {K.JUMP_RECORD}", ""]
    o += L._table(["Player", "Usual", "Line", "Breakout means", "Our chance"], [(f"{r['player']} ({r['team']})", f"{r['usual']:g}", f"{r['line']:g} {NAMES[r['market']].lower()}", f"{r['breakout_is']}+", _pct(r["breakout_chance"])) for r in j]) if j else ["None.", ""]
    c = state.get("breakout_calls") or {}
    if c.get("calls"):
        o += ["### Breakouts we named before kickoff", "", f"{c['hit']} of {c['graded']} graded calls got there; the chances we froze for them add up to {c['expected']}. Hits by who named them: {'; '.join(f"{w} {h} of {n}" for w, (h, n) in c['by'].items())}. Misses stay in.", ""]
        o += L._table(["Game", "Player", "Named by", "Needed", "Got", "Result"], [(r["game_id"], r["player"], r["who"], f"{r['bar']:g} {NAMES[r['market']].lower()}", "" if r["yards"] is None else f"{r['yards']:g}", {None: "waiting", True: "hit", False: "miss"}[r["hit"]]) for r in c["calls"]])
    return "\n".join(o)


# -- the loop ---------------------------------------------------------------------------------------------------------

def run(root=ROOT, write=False, ideas=1, kicks=None, now=None, jobs=None, live=True):
    root = Path(root)
    f = root / STORE / "state.json"
    state = json.loads(f.read_text()) if f.is_file() else {"schema": "ghost6-brain/1", "champion": {"name": "first", "settings": M.DEFAULT, "since": _now(), "replaced": None}, "tests": []}
    kicks = L.kickoffs() if kicks is None else kicks
    hist, snap, ids = H.load(root), M.snaps(root), L.player_ids(root)
    results = pd.read_csv(root / L.STORE / "results.csv.gz")
    quotes = L.saved_quotes(kicks, root)
    slate = {g: g.split("_")[2:] for g in kicks}
    lines = L.match(L.closing(quotes), slate, ids) if len(quotes) else pd.DataFrame(columns=[*L.LINE_COLS, "player_id", "team"])
    a, b = L.prob(lines.over), L.prob(lines.under)
    lines = lines.assign(fair=a / (a + b))
    avail, news = {}, None
    if live:
        clock = now or datetime.now(timezone.utc)
        nxt = {g: k for g, k in kicks.items() if timedelta(0) < datetime.fromisoformat(k.replace("Z", "+00:00")) - clock < timedelta(days=7)}
        if nxt:
            news = V.fetch({t for g in nxt for t in g.split("_")[2:]}, int(min(nxt, key=nxt.get)[5:7]), nxt, now=clock)
            avail = V.resolve(news, root)
            teams_read = len(avail)
            state["news"] = {"at": news["at"], "teams": teams_read, "problems": news["problems"], "changed": len(V.record(news, avail, root)) if write else None}
            avail["blind"] = V.blind(news)
    coming, skipped, notes = coming_games(hist, kicks, ids, lines, snap, root, now, avail=avail)
    if coming:
        coming["kicks"] = kicks
    known = pd.concat([results[[*M.KEY, "line", "fair_over"]], lines.rename(columns={"fair": "fair_over"}).dropna(subset=["player_id"])[[*M.KEY, "line", "fair_over"]]]).drop_duplicates(M.KEY)
    x = M.frame(hist, snap, known, coming)
    past = x if coming is None else x[~x.game_id.isin(coming["teams"].game_id)]
    state["forward"], graded = grade(hist, snap, root)
    state["breakout_calls"] = K.track(hist, root)
    best = measure(past, state["champion"]["settings"], root, write, jobs)
    best = test_next(past, state, best, root, write, ideas, jobs=jobs, results=results)
    p = priced(best, results)
    ko = pd.read_csv(root / "data/historical/line_results/closing_lines.csv.gz", usecols=["game_id", "kickoff_utc"]).drop_duplicates("game_id").set_index("game_id").kickoff_utc.to_dict() | kicks
    weights = M.fit_chance(p)
    rows = project(x, coming, state["champion"]["settings"], weights, lines, best_prices(quotes, ids, slate)) if coming else []
    if live and nxt:
        def second(teams):
            s = V.fetch(teams, news["week"], nxt)
            return V.resolve(s, root), V.blind(s)
        rows = alarm(rows, coming, avail, second)
    else:
        rows = alarm(rows, coming) if coming else rows
    state["breakout_types"] = K.strength(best)
    K.lower(rows, state["breakout_types"])
    state["reason"] = R.step(best, p, state["champion"]["settings"], graded, rows, root, _now(), write)
    state["situations"] = S.step(hist, coming)
    done = {(t["name"], t["against"]) for t in state["tests"]}
    against = key(state["champion"]["settings"], root)
    state |= {"at": _now(), "contract": CONTRACT, "accuracy": accuracy(best), "profit": profit(p, ko), "questions": questions(best), "chance_weights": [round(float(w), 4) for w in weights], "projection_ready": False, "through": int(best.k.max()),
              "ideas_left": sum((i["name"], against) not in done for i in json.loads(IDEAS.read_text())), "skipped": skipped, "notes": notes, "projected": len(rows)}
    if write:
        f.parent.mkdir(parents=True, exist_ok=True)
        state["frozen"] = freeze(rows, coming, notes, state["champion"]["name"], kicks, root, now) if coming else []
        for old in (root / STORE / "scores").glob("*.csv.gz"):              # only the champion's own scores are kept
            if old.name != f"{against}.csv.gz":
                old.unlink()
        f.write_text(json.dumps(state, indent=1) + "\n")
        (root / STORE / "REPORT.md").write_text(report(state, rows))
    return state, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--ideas", type=int, default=1, help="how many untested ideas to try")
    ap.add_argument("--jobs", type=int, help="processes; use 1 on a small machine")
    a = ap.parse_args(argv)
    s, _ = run(write=a.write, ideas=a.ideas, jobs=a.jobs)
    print(json.dumps({k: s[k] for k in ("at", "champion", "through", "accuracy", "profit", "questions", "news", "forward", "ideas_left", "skipped", "notes", "projected")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
