"""After the final whistle: grade every frozen projection, test the in-game drafts, and keep what is worth remembering.

    python -m one_model.learn GAME... [--write]

Order: the official game book grades each projection. Each in-game draft is then held up against the final: it HELD, FADED
or REVERSED. Then every real miss is questioned. Was it chances or yards per chance? One long play? Did he leave early? Did
the book's line see it? Did our own pregame notes point at it? How much of such a miss usually carries over to his next game
is measured on earlier games this season, not assumed (an upper limit: both games are held against the same recent average). One game proves nothing, so each lesson is a hypothesis with weight
0, a claim about when it applies and a result that would kill it. It goes to Ghost6 memory, so the next pregame recall for
that team shows it. Projections are never changed here. A second run changes nothing unless better evidence has arrived.
"""
from __future__ import annotations

import argparse
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence import reason as R
from one_model import live as V

ROOT = V.ROOT
SCHEMA = "one_model_lessons/1"
MOST = 6                  # player lessons kept per game: a list nobody reads teaches nothing
MAIN = ("pass_yds", "rush_rec_yds", "rec_yds", "rush_yds")
OFF = ("UNDERVALUED", "OVERVALUED")
ZONE_MORE = 1.8           # times a defense's usual yards to one part of the field before it is worth a note


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


# -- grades -----------------------------------------------------------------------------------------------------------

def actuals(doc, plays, root=ROOT):
    """({(player_id, market): result}, basis). A player the game book does not list is void, as a bet on him would be."""
    book, out = R.book(doc["game_id"], root), {}
    if book:
        for r in doc["players"]:
            b = book.get((r["team"], R.short(r["player"]))) if r["player"] else None
            if b is not None:
                out[r["player_id"], r["market"]] = float(b[r["market"]])
        return out, "official game book"
    seen = V.tally(V.tidy(plays))
    return {(r["player_id"], r["market"]): float(seen[r["player_id"]][r["market"]]) for r in doc["players"] if r["player_id"] in seen}, "play-by-play (provisional)"


def grade(doc, truth):
    out = []
    for r in doc["players"]:
        y = truth.get((r["player_id"], r["market"]))
        if y is None:
            continue
        g = {k: r.get(k) for k in ("player_id", "player", "team", "market", "usual", "projection", "low", "high", "line", "side", "chance", "read", "breakout_shown")}
        line, p = r.get("line"), r["projection"]
        g |= {"game_id": doc["game_id"], "actual": y, "in_range": r["low"] <= y <= r["high"], "label": V.label(r, y, y, False),
              "right_side": None if line is None or line in (y, p) else (y > line) == (p > line), "closer_than_line": None if line is None or abs(y - p) == abs(y - line) else abs(y - p) < abs(y - line)}
        out.append(g)
    return out


def summary(rows, doc, basis):
    said = {(r["player_id"]) for r in doc["players"]}
    d = pd.DataFrame(rows)
    side, near = d.right_side.dropna(), d.closer_than_line.dropna()
    return {"n": len(d), "players": int(d.player_id.nunique()), "did_not_play": len(said - set(d.player_id)), "basis": basis, "in_range": int(d.in_range.sum()), "in_range_share": round(float(d.in_range.mean()), 3),
            "right_side": int(side.sum()), "with_a_line": len(side), "closer_than_line": int(near.sum()), "closer_of": len(near),
            "labels": d.label.value_counts().to_dict(), "mae": {m: round(float((g.actual - g.projection).abs().mean()), 1) for m, g in d.groupby("market")}}


# -- the drafts made during the game ----------------------------------------------------------------------------------

def judge_drafts(past, rows):
    """Did what we thought at each quarter survive the rest of the game?"""
    final, out = {(r["player_id"], r["market"]): r for r in rows}, []
    for c in past:
        if c["checkpoint"] == "FINAL":
            continue
        for d in c["drafts"]:
            r = final.get((d["player_id"], d["market"]))
            if r is None or d["label"] == "NOT PROJECTED":
                continue
            up = (r["actual"] > r["projection"]) - (r["actual"] < r["projection"])
            want = {"UNDERVALUED": 1, "OVERVALUED": -1}.get(d["label"])
            v = ("HELD" if r["label"] == "SPOT ON" else "FADED" if r["in_range"] else "REVERSED") if want is None else "HELD" if r["label"] == d["label"] else "REVERSED" if up == -want else "FADED"
            out.append({"checkpoint": c["checkpoint"], "replayed": c["replayed"], "player": d["player"], "market": d["market"], "draft": d["label"], "said": d["text"], "final": r["actual"], "verdict": v})
    return out


# -- why, and does it last --------------------------------------------------------------------------------------------

@lru_cache(2)
def season_games(season, week, root=ROOT):
    """Per-player results of this season's earlier weeks, from the stored play-by-play."""
    out = []
    cols = ["posteam", "defteam", "qtr", "game_seconds_remaining", "pass_attempt", "rush_attempt", "sack", "complete_pass", "yards_gained", "two_point_attempt", "play_type", "pass_length", "pass_location",
            *[f"{w}_player_{k}" for w in ("receiver", "rusher", "passer") for k in ("id", "name")]]
    for f in sorted((Path(root) / "data/historical/pbp_log" / str(season)).glob("wk*/*.nflverse.parquet")):
        if int(f.parent.name[2:]) < week:
            out.append((int(f.parent.name[2:]), V.tidy(pd.read_parquet(f, columns=cols))))
    return tuple(out)


def carry_over(games):
    """How much of a surprise is still there in his next game: 0 is pure luck, 1 is a new normal. Surprise is against his last four games."""
    d = pd.concat([x.assign(week=w) for w, x in games], ignore_index=True)
    a, c = d[d.att], d[d.car]
    d = a.groupby([a.receiver_player_id.rename("id"), "week"]).agg(targets=("att", "sum"), rec_yds=("air", "sum")).join(c.groupby([c.rusher_player_id.rename("id"), "week"]).agg(carries=("car", "sum"), rush_yds=("ground", "sum")), how="outer")
    d = d.fillna(0.0).reset_index().sort_values(["id", "week"])
    out = {}
    for vol, yds, least in (("targets", "rec_yds", 3), ("carries", "rush_yds", 5)):
        x = d.copy()
        g = x.groupby("id")
        four = lambda c: g[c].transform(lambda s: s.shift().rolling(4, min_periods=3).mean())
        x["base"], x["ybase"] = four(vol), four(yds)
        x["ypc"], x["ypc0"] = x[yds] / x[vol].clip(lower=1), x.ybase / x.base.clip(lower=.5)
        x["dv"], x["de"] = x[vol] - x.base, x.ypc - x.ypc0
        x["nv"], x["ne"] = g[vol].shift(-1) - x.base, (g[yds].shift(-1) / g[vol].shift(-1).clip(lower=1)) - x.ypc0
        x = x[(x.base >= least) & x.nv.notna() & (x[vol] >= 2)]
        for name, a, b in (("chances", "dv", "nv"), ("yards per chance", "de", "ne")):
            out[f"{vol}: {name}"] = {"kept": round(float(np.polyfit(x[a], x[b], 1)[0]), 2), "player_games": len(x)} if len(x) >= 100 else {"kept": None, "player_games": len(x)}
    return out


def by_zone(d):
    x = d[d.att & d.pass_length.notna() & d.pass_location.notna()]
    return x.groupby(["defteam" if "defteam" in x else "posteam", x.pass_length + " " + x.pass_location]).agg(throws=("att", "sum"), yards=("air", "sum"))


def zone_lessons(gid, plays, games):
    """A part of the field this defense gave up far more to than it had all season."""
    d, out = V.tidy(plays), []
    if not games or "pass_length" not in d:
        return out
    past = pd.concat([by_zone(x) for _, x in games]).groupby(level=[0, 1]).yards.sum()
    n = pd.concat([x[x.att].groupby("defteam").size().rename("k").reset_index() for _, x in games]).groupby("defteam").size()
    away, home = gid.split("_")[2:]
    for (t, z), r in by_zone(d).iterrows():
        usual = float(past.get((t, z), 0)) / max(int(n.get(t, 0)), 1)
        if t in (away, home) and r.yards >= 40 and r.yards >= ZONE_MORE * usual:
            out.append({"kind": "defense_zone", "teams": [t], "player": None, "size": float(r.yards - usual), "zone": z,
                        "text": f"{t}'s defense gave up {r.yards:g} yards on {r.throws:g} throws {z}. It had given up {usual:.0f} a game there before this.", "cause": "one game against one quarterback",
                        "applies_when": f"The next quarterback to face {t} already throws {z} often.", "wrong_if": f"{t} is back near {usual:.0f} yards {z} next game."})
    return sorted(out, key=lambda x: -x["size"])[:2]


def left_early(s, d):
    """His last chance came long before his team stopped running plays."""
    rest = d[(d.posteam == s["team"]) & (d.gone > s["last"])]
    return len(rest) >= 25


def question(r, vol, seen, plays, row, keep, qb=None):
    """One player's miss, argued both ways. Returns the lesson."""
    m, p, y = r["market"], r["projection"], r["actual"]
    s = seen.get(r["player_id"])
    more = y > p
    word, vm = V.WORD[m], V.VOLUME.get(m)
    if vol is None and vm and s:                              # no row for his chances: our yards imply about this many
        vol = {"market": vm, "projection": round(p / (4.3 if vm == "carries" else 8), 1), "actual": s[vm]}
    why = "chances" if vm is None and m != "rush_rec_yds" else V.cause(y, p, vol["actual"], vol["projection"]) if vol else "mixed"
    for_, against = [], []
    text = f"{r['player']} had {y:g} {word}; we said {p:g} (range {r['low']:g} to {r['high']:g})."
    if vol:
        text += f" He got {vol['actual']:g} {V.WORD[vol['market']]} against {vol['projection']:g} expected."
        (for_ if why == "chances" else against).append("the chances themselves changed" if why == "chances" else "the chances were close to what we expected; the yards per chance were not")
    if s and more and s["long"] >= 25 and m in ("rec_yds", "rush_yds", "rush_rec_yds") and s["long"] >= .4 * y:
        against.append(f"one play was {s['long']:g} of the {y:g} yards")
    gone = bool(s) and not more and left_early(s, plays)
    if gone:
        against.append(f"his last chance came with {len(plays[(plays.posteam == s['team']) & (plays.gone > s['last'])])} team plays still to run. Check for an injury or a benching")
    if s is None and not more:
        against.append("he was listed as playing and was never thrown to or handed the ball. Check his snaps")
    if qb and qb["player_id"] != r["player_id"] and not more and why != "chances" and m in ("rec_yds", "receptions", "rush_rec_yds"):
        against.append(f"his quarterback had the same bad day ({qb['actual']:g} passing yards against {qb['projection']:g}), so this is one miss, not two")
    line = r.get("line")
    if line is not None and abs(line - p) >= .1 * max(p, 1) and (line > p) == more:
        for_.append(f"the book's line of {line:g} leaned the right way and we did not follow it")
    notes = [w for w in [*(row.get("role") or []), *((row.get("doubt") or {}).get("asks") or [])]]
    up = [w for w in notes if re.search(r" up |out or new|big share", w)] if more else [w for w in notes if re.search(r" down |new|missed|under six", w)]
    if up:
        for_.append("our own notes had it before kickoff: " + "; ".join(dict.fromkeys(up)))
    stat = keep.get(f"{'carries' if m in ('rush_yds', 'carries') else 'targets'}: {'chances' if why == 'chances' else 'yards per chance'}") if m not in ("pass_yds", "pass_att") else None
    lasts = "ROLE MAY HAVE CHANGED" if why == "chances" and not gone and s is not None else "UNKNOWN UNTIL HIS STATUS IS CHECKED" if gone or s is None else "MOSTLY LUCK UNTIL IT REPEATS"
    if stat and stat["kept"] is not None:
        what = "a change in chances" if why == "chances" else "a swing in yards per chance"
        text += f" This season at most {max(stat['kept'], 0):.0%} of {what} was still there the next game."
    kind = "undervalued" if more else "overvalued"
    q = vol or r
    applies = {"ROLE MAY HAVE CHANGED": f"{r['player']} plays again with the same teammates and quarterback. Ask the role question before the yards question.",
               "MOSTLY LUCK UNTIL IT REPEATS": f"Do not chase it: keep {r['player']} near his usual unless the chances also move.",
               "UNKNOWN UNTIL HIS STATUS IS CHECKED": f"{r['player']} is on the injury report or his snaps fell."}[lasts]
    wrong = f"He is back near {q['projection']:g} {V.WORD[q['market']]} next game." if why == "chances" else f"The yards per chance stay {'high' if more else 'low'} for three more games."
    return {"kind": kind, "teams": [r["team"]], "player": r["player"], "market": m, "size": abs(y - p) / max(r["high"] - r["low"], 1), "text": text, "cause": why, "judgement": lasts,
            "for_it_being_real": for_, "for_it_being_luck": against, "applies_when": applies, "wrong_if": wrong}


def lessons(doc, rows, plays, drafts, games):
    gid, d = doc["game_id"], V.tidy(plays)
    seen, by, row = V.tally(d), {(r["player_id"], r["market"]): r for r in rows}, {(r["player_id"], r["market"]): r for r in doc["players"]}
    keep, out = carry_over(games) if games else {}, []
    cold = {r["team"]: r for r in rows if r["market"] == "pass_yds" and r["actual"] < .7 * r["projection"] and r["projection"] >= 120}
    for i in dict.fromkeys(r["player_id"] for r in rows):
        mine = [r for r in rows if r["player_id"] == i and r["label"] in OFF]
        if not mine:
            continue
        r = min(mine, key=lambda r: MAIN.index(r["market"]) if r["market"] in MAIN and r["market"] != "rush_rec_yds" else 9)
        if r["market"] == "rush_rec_yds" and len(mine) > 1:
            r = next(x for x in mine if x is not r)
        if max(r["projection"], r["actual"]) < (15 if "yds" in r["market"] else 3):
            continue
        out.append(question(r, by.get((i, V.VOLUME.get(r["market"]))), seen, d, row[i, r["market"]], keep, cold.get(r["team"])))
    out = sorted(out, key=lambda x: -x["size"])[:MOST]
    for i, s in seen.items():
        if i not in {r["player_id"] for r in doc["players"]} and (s["targets"] >= 4 or s["carries"] >= 6):
            out.append({"kind": "not_projected", "teams": [s["team"]], "player": s["name"], "size": 1.0, "cause": "chances", "judgement": "COVERAGE GAP",
                        "text": f"{s['name']} had {s['targets']:g} targets and {s['carries']:g} carries for {s['rush_rec_yds']:g} yards, and we had no projection for him.", "for_it_being_real": ["he had real work"], "for_it_being_luck": [],
                        "applies_when": f"{s['name']} is active for {s['team']}. Give him a projection.", "wrong_if": "He is back to one or two chances."})
    good = sorted({r["player"] for r in rows if r["market"] in ("rec_yds", "rush_yds", "pass_yds") and r["projection"] >= 20 and r["label"] == "SPOT ON"})
    if good:
        out.append({"kind": "spot_on", "teams": sorted(gid.split("_")[2:]), "player": None, "size": 0.0, "cause": "none", "judgement": "THE READ WORKED", "text": "Yards we had right: " + ", ".join(good) + ".",
                    "for_it_being_real": [], "for_it_being_luck": [f"{len(good)} player{'s' * (len(good) > 1)} in one game"], "applies_when": "Same roles next game. No change is needed.", "wrong_if": "Two bad misses in a row for the same player."})
    out += [{**z, "judgement": "WATCH", "for_it_being_real": [], "for_it_being_luck": ["one game"]} for z in zone_lessons(gid, plays, games)]
    for x in out:
        x["id"] = f"{slug(gid)}-{slug(x['kind'])}-{slug(x['player'] or x.get('zone') and x['teams'][0] + '-' + x['zone'] or 'game')}"
        seen_live = [k for k in drafts if x["player"] and k["player"] == x["player"] and k["draft"] in OFF and k["verdict"] == "HELD"]
        x["first_seen"] = seen_live[0]["checkpoint"] + (" (replayed)" if seen_live[0]["replayed"] else "") if seen_live else "FINAL" if x["kind"] in ("undervalued", "overvalued") else None
        x |= {"status": "research_only", "numerical_weight": 0, "size": round(x["size"], 2)}
    return out, keep


# -- save -------------------------------------------------------------------------------------------------------------

def text(d):
    g = d["graded"]
    o = [f"# {d['game_id']}: what this game taught us", "", f"Made by `python -m one_model.learn`. Projections were frozen {d['projection_made_at'][:16].replace('T', ' ')} UTC, before the {d['kickoff_utc'][:16].replace('T', ' ')} UTC kickoff, and graded on the {g['basis']}.",
         "", f"**{g['in_range']} of {g['n']} results ({g['in_range_share']:.0%}) were inside our 80% range.** We were on the right side of the book's line {g['right_side']} of {g['with_a_line']} times, and closer than the line {g['closer_than_line']} of {g['closer_of']}.",
         f"{g['did_not_play']} projected players did not play and are not counted.", "", "## Lessons", "", "One game is a hint, not proof. Every lesson has weight 0 until later games agree.", ""]
    for x in d["lessons"]:
        o += [f"### {x['player'] or ' and '.join(x['teams'])}: {x['kind'].replace('_', ' ')}", "", x["text"], ""]
        o += [f"- **Our judgement:** {x['judgement'].lower()} (cause: {x['cause']})"]
        o += [f"- **Could be real:** {'; '.join(x['for_it_being_real'])}"] if x["for_it_being_real"] else []
        o += [f"- **Could be luck:** {'; '.join(x['for_it_being_luck'])}"] if x["for_it_being_luck"] else []
        o += [f"- **Use it when:** {x['applies_when']}", f"- **Drop it if:** {x['wrong_if']}"] + ([f"- **First seen:** {x['first_seen']}"] if x["first_seen"] else []) + [""]
    v = pd.DataFrame(d["drafts"])
    if len(v):
        note = "These checks were replayed after the game from its play-by-play. " if v.replayed.all() else ""
        o += ["## Did the in-game reads hold up?", "", note + "HELD means the final agreed. REVERSED means it went the other way.", "", "| When | Held | Faded | Reversed |", "|---|---|---|---|"]
        o += [f"| {c} | " + " | ".join(str(int((x.verdict == k).sum())) for k in ("HELD", "FADED", "REVERSED")) + " |" for c, x in v.groupby("checkpoint", sort=False)]
        o += ["", *[f"- {r.checkpoint}: {r.said}. Final {r.final:g}. **{r.verdict}**" for r in v[v.draft.isin(OFF)].itertuples()], ""]
    return "\n".join(o)


def remember(d, store=None):
    """Weight-0 lessons in Ghost6 memory. The same lesson is written once."""
    from ghost6.memory import MemoryStore
    s = store or MemoryStore()
    try:
        items = [("external_lesson", f"one_model:{x['id']}", {"source_type": "one_model_postgame_v1", "lesson_id": x["id"], "teams": x["teams"], "mechanism": x["text"], "judgement": x["judgement"], "applicable_situations": [x["applies_when"]],
                  "contradictory_evidence": x["for_it_being_luck"], "supporting_evidence": {"game_id": d["game_id"], "basis": d["graded"]["basis"], "for_it_being_real": x["for_it_being_real"], "first_seen": x["first_seen"]},
                  "caveats": ["One game. A hypothesis, not a proven effect.", f"Drop it if: {x['wrong_if']}"], "confidence": "low", "evidence_class": "single_game", "validation_status": "unvalidated_recall_only",
                  "activation_status": "quarantined", "numeric_weight": 0, "mandatory_recall": False, "source_ref": f"{V.STORE}/{d['game_id']}/lessons.json"}, d["learned_at"]) for x in d["lessons"]]
        done = s.put_many(items)
        back = {r["rid"] for t in items for r in s.query("external_lesson", key=t[1])}
        return {"written": sum(r["created"] for r in done), "known": sum(not r["created"] for r in done), "read_back": all(r["rid"] in back for r in done)}
    finally:
        if store is None:
            s.close()


def final_at(gid, root=ROOT):
    f = Path(root) / "research/learning_state/game_states.json"
    return (json.loads(f.read_text())["games"].get(gid) or {}).get("final_detected_at") if f.is_file() else None


def run(gid, write=False, root=ROOT, store=None, redo=False, final=None):
    f = Path(root) / V.STORE / gid
    old = json.loads((f / "lessons.json").read_text()) if (f / "lessons.json").is_file() else None
    done = final or final_at(gid, root)
    if done is None:
        raise ValueError(f"{gid}: not final yet")
    if old and not redo and old["graded"]["basis"] == "official game book":
        return {**old, "unchanged": True}
    doc, plays = V.frozen(gid, root), V.saved(gid, root)
    truth, basis = actuals(doc, plays, root)
    if old and not redo and old["graded"]["basis"] == basis:
        return {**old, "unchanged": True}
    if write and {"Q1", "HALF", "Q3", "FINAL"} - {r["checkpoint"] for r in V.history(gid, root)}:
        V.run(gid, replay=True, write=True, root=root)          # the quarters nobody watched live, labelled as replayed
    rows, s, w = grade(doc, truth), *gid.split("_")[:2]
    past = V.history(gid, root)
    drafts = judge_drafts(past, rows)
    found, keep = lessons(doc, rows, plays, drafts, season_games(int(s), int(w), root))
    d = {"schema": SCHEMA, "game_id": gid, "final_at": done, "learned_at": V.now(), "kickoff_utc": doc["kickoff_utc"], "projection_made_at": doc["made_at"], "graded": summary(rows, doc, basis), "carry_over": keep,
         "lessons": found, "drafts": drafts, "rows": rows, "numerical_weight": 0, "projection_ready": False}
    if old and old["lessons"] == found:
        d["learned_at"] = old["learned_at"]
    if write:
        f.mkdir(parents=True, exist_ok=True)
        d["memory"] = remember(d, store)
        (f / "lessons.json").write_text(json.dumps(d, indent=1) + "\n")
        (f / "LESSONS.md").write_text(text(d))
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game", nargs="+")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--redo", action="store_true", help="work a finished game out again")
    ap.add_argument("--final-at", help="when the game was found to be final, if the state file does not say yet")
    a = ap.parse_args(argv)
    bad = 0
    for g in a.game:
        try:
            d = run(g, a.write, redo=a.redo, final=a.final_at)
        except (OSError, ValueError, KeyError) as e:
            print(f"{g}: LEARN_FAILED {type(e).__name__}: {e}")
            bad = 1
            continue
        print(text(d) if not a.write else f"{g}: {d['graded']['n']} graded ({d['graded']['basis']}), {len(d['lessons'])} lessons, memory {d.get('memory')}" + (" [unchanged]" if d.get("unchanged") else ""))
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
