"""The questioning step of the daily run: grade, explain, check old lessons, form new ideas, doubt the next forecasts.

It is arithmetic and fixed rules, not thought. What it adds is discipline: a lesson is a claim that is measured again on
every run, on past seasons and on games played after it was learned; an idea comes from a real miss and must hold in two
seasons; a doubt is raised only if forecasts with that doubt really did miss by more. It never changes a projection. Only
`brain.judge` can do that.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

LESSONS = Path(__file__).with_name("lessons.json")
BOOKS = "data/gamebooks"
TRIED = "research/learning_state/brain/hypotheses.json"
FAR = 1.2                          # line against our number
JUMP = 1.25                        # line against his usual
VOLUME = {"receptions": "targets", "rec_yds": "targets", "rush_yds": "carries", "pass_yds": "pass_att"}
WORD = {"targets": "targets", "carries": "carries", "pass_att": "passes"}
NAME = {"targets": "targets", "receptions": "catches", "rec_yds": "receiving yards", "carries": "carries", "rush_yds": "rushing yards", "rush_rec_yds": "rushing plus receiving yards", "pass_att": "passes", "pass_yds": "passing yards"}
CODES = {"HST": "HOU", "BLT": "BAL", "CLV": "CLE", "ARZ": "ARI", "LAR": "LA"}          # game book spelling to ours
FEW = 30                           # new results needed before they can speak about a lesson

# What was known before kickoff. Each is one yes or no question about a forecast.
FACTS = {
    "the quarterback was new": lambda d: d.new_qb == 1,
    "he had under six earlier games": lambda d: d.games < 6,
    "his snaps were up 10 points": lambda d: d.snap_trend >= .10,
    "his snaps were down 10 points": lambda d: d.snap_trend <= -.10,
    "he had just missed time": lambda d: (d.gap > 1) & (d.gap < 80),
    "his team was favored by 7 or more": lambda d: d.spread >= 7,
    "his team was an underdog by 7 or more": lambda d: d.spread <= -7,
    "the line was 1.2 times our number or more": lambda d: d.line >= FAR * d.q50,
    "the line was under five sixths of our number": lambda d: d.line <= d.q50 / FAR,
    "the line was 1.25 times his usual or more": lambda d: d.line >= JUMP * d.usual,
    "the line was three quarters of his usual or less": lambda d: d.line <= .75 * d.usual,
    "we were 1.25 times his usual or more": lambda d: d.q50 >= JUMP * d.usual,
    "we were three quarters of his usual or less": lambda d: d.q50 <= .75 * d.usual,
}


# -- results ----------------------------------------------------------------------------------------------------------

def short(name):
    """'Marvin Harrison Jr.' -> 'M.Harrison', the way a game book prints it."""
    first, *rest = re.sub(r"\s+(Jr\.?|Sr\.?|I{2,3}|IV|V)$", "", name.strip()).split(" ")
    return f"{first[0]}.{' '.join(rest)}"


def book(gid, root=Path(".")):
    """{(team, 'F.Last'): results} from the official game book, or None when it is not stored yet. A listed player with no line in a table has zeros."""
    s, w = gid.split("_")[:2]
    f = Path(root) / BOOKS / s / f"wk{int(w):02d}" / gid / "parsed"
    if not all((f / f"{n}.csv").is_file() for n in ("participation", "passing", "receiving", "rushing")):
        return None
    out, p = {}, pd.read_csv(f / "participation.csv")
    if (f / "lineups.csv").is_file():                                    # starters are listed apart from the substitutes
        p = pd.concat([p, pd.read_csv(f / "lineups.csv").assign(list_name="starter")], ignore_index=True)
    cols = {"passing": {"att": "pass_att", "yds": "pass_yds"}, "receiving": {"tar": "targets", "rec": "receptions", "yds": "rec_yds"}, "rushing": {"att": "carries", "yds": "rush_yds"}}
    twice = set(p[p.duplicated(["team_abbr", "player"], keep=False) & p.position.isin(["QB", "RB", "FB", "WR", "TE"])].drop_duplicates(["team_abbr", "player", "number"]).loc[lambda q: q.duplicated(["team_abbr", "player"])][["team_abbr", "player"]].itertuples(index=False, name=None))
    for r in p[~p.list_name.astype(str).str.contains("not", case=False)].itertuples():
        out[r.team_abbr, r.player] = dict.fromkeys(("pass_att", "pass_yds", "targets", "receptions", "rec_yds", "carries", "rush_yds"), 0.0)
    for n, c in cols.items():
        d = pd.read_csv(f / f"{n}.csv")
        for r in d[(d.scope == "final") & ~d.is_total.astype(bool)].to_dict("records"):
            a = out.setdefault((r["team_abbr"], r["player"]), dict.fromkeys(("pass_att", "pass_yds", "targets", "receptions", "rec_yds", "carries", "rush_yds"), 0.0))
            a.update({v: float(r[k]) for k, v in c.items()})
    for a in out.values():
        a["rush_rec_yds"] = a["rush_yds"] + a["rec_yds"]
    return {(CODES.get(k[0], k[0]), k[1]): v for k, v in out.items() if k not in twice}


def facts(r):
    """The pregame facts of one frozen forecast. Older files kept them only as words."""
    if "facts" in r:
        return r["facts"]
    t = " | ".join([*r.get("why", []), *r.get("role", [])])
    f = lambda p: re.search(p, t)
    s, g, n = f(r"snap share (up|down) (\d+)"), f(r"(favored by|underdog by) ([\d.]+)"), f(r"only (\d+) earlier games")
    return {"new_qb": float("different starting quarterback" in t), "games": float(n[1]) if n else 99.0, "gap": None, "snap_trend": (1 if s[1] == "up" else -1) * int(s[2]) / 100 if s else 0.0,
            "spread": (1 if g[1][0] == "f" else -1) * float(g[2]) if g else 0.0}


# -- why it missed ----------------------------------------------------------------------------------------------------

def true_facts(d):
    """One list per row of the facts that were true."""
    k = {n: np.asarray(f(d).fillna(False), bool) for n, f in FACTS.items()}
    return [[n for n in FACTS if k[n][i]] for i in range(len(d))]


def explain(d):
    """For each forecast outside its 80% range: more work, or more yards from the same work?"""
    by, out = {(r["game_id"], r["player_id"], r["market"]): r for r in d.to_dict("records")}, []
    seen = true_facts(d)
    for r, known in zip(d.to_dict("records"), seen):
        if r["low"] <= r["actual"] <= r["high"]:
            continue
        side = "more" if r["actual"] > r["high"] else "fewer"
        v = by.get((r["game_id"], r["player_id"], VOLUME.get(r["market"])))
        if v is None:
            why = "chances" if r["market"] in WORD else "mixed"
            say = f"{r['actual']:g} against {r['projection']:g} expected"
        else:
            a, e = np.log((v["actual"] + .5) / (v["projection"] + .5)), np.log(max(r["actual"], .5) / max(r["projection"], .5))
            why = "chances" if a * e > 0 and abs(a) >= abs(e) / 2 else "yards per chance"
            say = f"{v['actual']:g} {WORD[v['market']]} against {v['projection']:g} expected"
        out.append({"game_id": r["game_id"], "player": r["player"], "market": r["market"], "projection": r["projection"], "actual": r["actual"], "side": side, "cause": why, "say": say, "known_before": known})
    return out


# -- does a claim hold ------------------------------------------------------------------------------------------------

def clear(v, games, level=.95):
    """Mean with an interval that treats each game as one draw, so a strict level needs no huge resample."""
    v, g = np.asarray(v, float), np.asarray(games)
    if len(v) < 2:
        return None
    s = pd.Series(v - v.mean()).groupby(g).sum().to_numpy()
    k, e = len(s), NormalDist().inv_cdf((1 + level) / 2)
    if k < 10:
        return None
    w = e * np.sqrt((s ** 2).sum() * k / (k - 1)) / len(v)
    return [round(float(x), 4) for x in (v.mean(), v.mean() - w, v.mean() + w)]


def says(ci, expect):
    if ci is None:
        return "too few"
    if expect == "level":
        return "agrees" if ci[1] <= 0 <= ci[2] else "against"
    lo, hi = (ci[1], ci[2]) if expect == "above" else (-ci[2], -ci[1])
    return "agrees" if lo > 0 else "against" if hi < 0 else "unclear"


def values(name, d):
    """The number each lesson is about, one per forecast it speaks on, and which rows those are."""
    yards = d.market.isin(["rec_yds", "rush_yds"])
    far = (d.line >= FAR * d.q50) & (d.q50 > 0) & d.market.isin(["receptions", "rec_yds", "rush_yds", "rush_rec_yds", "pass_yds"])
    if name == "line_jump_breakout":
        z = d[yards & (d.line >= JUMP * d.usual) & d.breakout_chance.notna()]
        return z, (z.actual >= np.maximum(1.5 * z.usual, 60)) * 1.0 - z.breakout_chance
    if name == "line_far_above_us":
        z = d[far & (d.actual != d.q50)]
        return z, (z.actual > z.q50) - .5
    if name == "far_line_is_not_a_bet":                                  # what the under returned at its own price
        z = d[far & (d.actual != d.line) & d.under_needs.notna()]
        return z, np.where(z.actual < z.line, 1 / z.under_needs - 1, -1.0)
    if name == "rushing_leans_to_line":
        z = d[(d.market == "rush_yds") & d.line.notna() & d.leaned]
        old = ((z.q50 - .25 * z.line) / .75).clip(lower=0)
        return z, (z.actual - old).abs() - (z.actual - z.q50).abs()
    if name == "big_gap_says_too_much":
        z = d[(d.said - d.needs >= .02) & d.won.notna()]
        return z, z.won.astype(float) - z.said
    if name == "top_three_are_honest":
        z = d[yards & d.breakout_chance.notna()]
        z = z[z.groupby("game_id").breakout_chance.rank(ascending=False, method="first") <= 3]
        return z, (z.actual >= np.maximum(1.5 * z.usual, 60)) * 1.0 - z.breakout_chance
    raise KeyError(f"no check named {name}")


def review(past, priced, new, lessons=None):
    """Every lesson, measured again: each past season, then only the games played after it was learned."""
    out = []
    for q in lessons or json.loads(LESSONS.read_text()):
        src = priced if q["check"] in ("big_gap_says_too_much", "far_line_is_not_a_bet") else past
        r = {k: q[k] for k in ("id", "lesson", "from", "learned_at", "changes")}
        for s in (2025, 2026):
            z, v = values(q["check"], src[src.season == s])
            r[str(s)] = {"forecasts": len(z), "result": clear(v, z.game_id)}
        since = new[new.kickoff > pd.Timestamp(q["learned_at"])] if len(new) else new
        n, v = values(q["check"], since) if len(since) else (since, np.array([]))
        r["since"] = {"forecasts": len(n), "average": round(float(np.mean(v)), 4) if len(n) else None, "result": clear(v, n.game_id) if len(n) >= FEW else None}
        a, b, c = says(r["2025"]["result"], q["expect"]), says(r["2026"]["result"], q["expect"]), says(r["since"]["result"], q["expect"])
        r["verdict"] = "DOUBTED" if c == "against" or "against" in (a, b) else "CONFIRMED ON NEW GAMES" if c == "agrees" and a == b == "agrees" else "HOLDS IN BOTH SEASONS" if a == b == "agrees" else "NOT PROVEN"
        out.append(r)
    return out


# -- new ideas from misses --------------------------------------------------------------------------------------------

def wonder(misses, past, tried, at):
    """Turn what the misses had in common into claims, and test each once: 2025 first, at a level set by how many were asked, then 2026."""
    ask = {}
    for m in misses:
        for f in m["known_before"]:
            ask.setdefault((f, m["market"], "low" if m["side"] == "more" else "high"), []).append(f"{m['player']} ({m['game_id'][8:].replace('_', ' at ')})")
    done = {t["id"] for t in tried}
    ask = {k: v for k, v in ask.items() if f"{k[0]}|{k[1]}|{k[2]}" not in done}
    new = []
    for (f, market, way), who in sorted(ask.items()):
        z = past[(past.market == market) & (past.actual != past.q50)].copy()
        z["v"] = ((z.actual > z.q50) - .5) * (1 if way == "low" else -1)
        k = np.asarray(FACTS[f](z).fillna(False), bool)
        z["v"] -= z.season.map(z[~k].groupby("season").v.mean())                   # against the same market without this fact
        a, b = (z[k & (z.season == s)] for s in (2025, 2026))
        ra, rb = clear(a.v, a.game_id, 1 - .05 / len(ask)), clear(b.v, b.game_id)
        few = min(len(a), len(b)) < 60 or ra is None or rb is None
        ok = not few and ra[1] > 0 and rb[1] > 0
        new.append({"id": f"{f}|{market}|{way}", "idea": f"We are too {way} on {NAME[market]} when {f}.", "from": sorted(set(who)), "asked_with": len(ask), "2025": {"forecasts": len(a), "result": ra}, "2026": {"forecasts": len(b), "result": rb},
                    "verdict": "TOO FEW" if few else "HELD" if ok else "REJECTED", "at": at})
    return new


# -- doubt ------------------------------------------------------------------------------------------------------------

def expected_miss(past):
    """How far off a forecast of this size usually is, per market, from 2025 only."""
    return {m: np.polyfit(np.sqrt(g.q50.clip(lower=0)), (g.actual - g.q50).abs(), 2) for m, g in past[past.season == 2025].groupby("market")}


def worth_asking(past):
    """Which facts really go with bigger misses than the size of the forecast explains, in both seasons."""
    fit = expected_miss(past)
    d = past[past.q50 > 0].copy()
    size = np.array([np.polyval(fit[m], np.sqrt(q)) for m, q in zip(d.market, d.q50)])
    d["rel"] = (d.actual - d.q50).abs() / np.maximum(size, .3)
    out = []
    for n, f in FACTS.items():
        k, r = np.asarray(f(d).fillna(False), bool), {}
        for s in (2025, 2026):
            z = d[k & (d.season == s)]
            r[str(s)] = clear(z.rel - d[~k & (d.season == s)].rel.mean(), z.game_id, 1 - .05 / len(FACTS) if s == 2025 else .95)
        out.append({"fact": n, **r, "worth_asking": bool(r["2025"] and r["2026"] and r["2025"][1] > 0 and r["2026"][1] > 0)})
    return out


def doubt(rows, asks, ideas=()):
    """Question each coming projection. Adds words and a level; the numbers stay as they are."""
    ok = {a["fact"] for a in asks if a["worth_asking"]}
    held = {}
    for i in ideas:
        if i["verdict"] == "HELD":
            f, m, way = i["id"].split("|")
            held.setdefault(m, {})[f] = way
    by = {(r["game_id"], r["player_id"], r["market"]): r for r in rows}
    if not rows:
        return rows
    d = pd.DataFrame([{**facts(r), "q50": r["projection"], "usual": r["usual"], "line": r.get("line")} for r in rows]).astype(float)
    for r, known in zip(rows, true_facts(d)):
        v, o = by.get((r["game_id"], r["player_id"], VOLUME.get(r["market"]))), {}
        if v and v["projection"] >= 1:
            each = r["projection"] / v["projection"]
            o["rests_on"] = f"{v['projection']:g} {WORD[v['market']]}. At {v['low']:g} he gets about {each * v['low']:.0f}, at {v['high']:g} about {each * v['high']:.0f}"
        h = held.get(r["market"], {})
        o["asks"] = [n + (f" (we are usually too {h[n]})" if n in h else "") for n in known if n in ok or n in h]
        o["also_true"] = [n for n in known if n not in ok and n not in h]
        o["level"] = "HIGH" if o["asks"] else "NORMAL"
        r["doubt"] = o
    return rows


def doubt_record(d):
    """Did the forecasts we doubted miss by more? Only files that stored a doubt before kickoff count."""
    z = d[d.doubted.notna()] if len(d) else d
    r = {n: {"forecasts": len(g), "in_range": round(float(((g.actual >= g.low) & (g.actual <= g.high)).mean()), 3)} for n, g in z.groupby("doubted")} if len(z) else {}
    return r


# -- the step ---------------------------------------------------------------------------------------------------------

def past_frame(best, champion):
    return best.assign(leaned=bool((champion.get("lean") or {}).get("rush_yds")))


def graded_frame(rows):
    """The brain's graded rows with the names the checks use."""
    if not len(rows):
        return pd.DataFrame()
    d = pd.DataFrame(rows)
    f = pd.DataFrame(d.facts.tolist(), index=d.index).astype(float)
    d = pd.concat([d.drop(columns=["facts", "gap"]), f], axis=1)          # here gap means weeks since his last game, not the gap to the price
    d["kickoff"] = pd.to_datetime(d.kickoff_utc, utc=True, format="ISO8601")
    return d.assign(q50=d.projection, under_needs=np.nan, said=d.chance.astype(float), needs=d.price_needs.astype(float), line=d.line.astype(float), breakout_chance=d.breakout_chance.astype(float))


def step(best, priced, champion, graded, rows, root, at, write=False):
    past, new = past_frame(best, champion), graded_frame(graded)
    f = Path(root) / TRIED
    tried = json.loads(f.read_text()) if f.is_file() else []
    misses = explain(new) if len(new) else []
    ideas = wonder(misses, past, tried, at)
    asks = worth_asking(past)
    doubt(rows, asks, tried + ideas)
    if write and ideas:
        f.write_text(json.dumps(tried + ideas, indent=1) + "\n")
    pp = priced.assign(leaned=False, under_needs=(100 / (priced.under + 100)).where(priced.under > 0, -priced.under / (100 - priced.under)))
    games = [{"game_id": g, "forecasts": len(z), "in_range": round(float(((z.actual >= z.low) & (z.actual <= z.high)).mean()), 3), "with_a_line": int(z.right.notna().sum()), "right_side": int((z.right == True).sum()), "graded_from": z.source.iloc[0]}         # noqa: E712
             for g, z in new.groupby("game_id")] if len(new) else []
    return {"games": games, "misses": misses, "lessons": review(past, pp, new), "ideas": (tried + ideas)[-200:], "new_ideas": len(ideas), "asks": asks, "doubt_record": doubt_record(new)}


def _ci(r, pct=True):
    if not r:
        return "too few"
    return f"{100 * r[0]:+.1f} ({100 * r[1]:+.1f} to {100 * r[2]:+.1f})" if pct else f"{r[0]:+.2f} ({r[1]:+.2f} to {r[2]:+.2f})"


def report(s, rows, table):
    o = ["## What did it learn, and does it still hold?", "", "Fixed rules, not thought: every lesson is measured again each run. Points above or below what was expected, 95% interval. \"New games\" are only those played after the lesson was learned.", ""]
    o += table(["Lesson", "2025", "2026", "New games", "Verdict", "What it changes"], [(q["lesson"], *[_ci(q[y]["result"], q["id"] != "rushing_leans_to_line") for y in ("2025", "2026")], str(q["since"]["forecasts"]), q["verdict"], q["changes"]) for q in s["lessons"]])
    o += ["Rushing is in yards of average miss saved; the others are percentage points.", "", "### Finished games, frozen forecasts", ""]
    o += table(["Game", "Forecasts", "Inside the 80% range", "Right side of the line", "Results from"], [(g["game_id"], g["forecasts"], f"{100 * g['in_range']:.0f}%", f"{g['right_side']} of {g['with_a_line']}", g["graded_from"]) for g in s["games"]]) if s["games"] else ["None yet.", ""]
    if s["misses"]:
        o += ["### Outside the range, and why", ""]
        o += table(["Game", "Player", "Said", "Got", "Cause", "Detail", "Known before kickoff"], [(m["game_id"][8:], m["player"], f"{m['projection']:g} {NAME[m['market']]}", f"{m['actual']:g}", m["cause"], m["say"], "; ".join(m["known_before"]) or "nothing we track") for m in s["misses"]])
    h = [i for i in s["ideas"] if i["verdict"] == "HELD"]
    n = {v: sum(i["verdict"] == v for i in s["ideas"]) for v in ("HELD", "REJECTED", "TOO FEW")}
    o += ["### Ideas it formed from its own misses", "", f"{len(s['ideas'])} so far: {n['HELD']} held in both seasons, {n['REJECTED']} rejected, {n['TOO FEW']} with too few past cases. An idea that held changes no number until `judge` accepts a fix built on it.", ""]
    o += table(["Idea", "Came from", "2025", "2026"], [(i["idea"], ", ".join(i["from"]), _ci(i["2025"]["result"]), _ci(i["2026"]["result"])) for i in h]) if h else ["None has held.", ""]
    ok = [a for a in s["asks"] if a["worth_asking"]]
    o += ["### Questions it asks its own projections", "", f"Of {len(s['asks'])} doubts tried, {len(ok)} really go with bigger misses in both seasons: " + ("; ".join(a["fact"] for a in ok) or "none") + ". Those, and the ideas above that held, raise the doubt to HIGH.", ""]
    z = sorted((r for r in rows if r.get("doubt", {}).get("level") == "HIGH" and r["player"] and r["market"] in ("rec_yds", "rush_yds", "pass_yds", "rush_rec_yds")), key=lambda r: -(r["line"] / max(r["projection"], 1)))[:20]
    o += table(["Player", "We say", "Line", "Doubt", "Rests on"], [(f"{r['player']} ({r['team']})", f"{r['projection']:g} {NAME[r['market']]}", f"{r['line']:g}", "; ".join(r["doubt"]["asks"]), r["doubt"].get("rests_on", "")) for r in z]) if z else ["No coming projection is doubted.", ""]
    if s["doubt_record"]:
        o += ["Record on new games: " + "; ".join(f"{k} doubt, {v['forecasts']} forecasts, {100 * v['in_range']:.0f}% inside the range" for k, v in s["doubt_record"].items()) + ".", ""]
    return o
