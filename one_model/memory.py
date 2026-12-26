"""What past games taught us that fits this one. Only lessons about these teams, these players or this kind of game, each with the reason it applies.

Everything here is context. No lesson changes a projection, and a lesson that did not hold up when tested is shown as a
warning, so the same wrong idea is not used again.
"""
from __future__ import annotations

import json
from pathlib import Path

from engines.intelligence.situations import NAMES
from ghost6.intake import external_lessons_for
from one_model.contract import result, utc, who
from one_model.lineup import frozen, saved
from one_model.opportunity import roster

STORE = "research/learning_state/one_model"
BRAIN = "research/learning_state/brain/state.json"
MISTAKES = Path("engines/intelligence/mistakes.json")
PROVEN = ("HELD", "HOLDS IN BOTH SEASONS", "CONFIRMED ON NEW GAMES")
JUMP, FAR = 1.25, 1.2                                                       # the same limits engines/intelligence/reason.py tests


def our_games(ctx, names):
    """Lessons this model wrote after its own finished games, kept when the team or the player is in this one."""
    out, src = [], []
    for f in sorted((Path(ctx.root) / STORE).glob("*/lessons.json")):
        d = json.loads(f.read_text())
        if d.get("game_id") == ctx.game_id or not d.get("final_at") or utc(d["final_at"]) >= ctx.as_of:
            continue
        kept = False
        for q in d["lessons"]:
            teams, player, why = {q["teams"]} if isinstance(q.get("teams"), str) else set(q.get("teams") or []), q.get("player"), None
            if player:
                here = [k for k in names if k.split("|")[1] == who("", player)[1:] and (not teams or names[k] & teams or k.split("|")[0] in teams)]
                why, key = (f"{player} plays in this game", here[0]) if here else (None, None)
            else:
                key, both = None, teams & {ctx.away, ctx.home}
                why = f"{' and '.join(sorted(both))} {'are' if len(both) > 1 else 'is'} in this game" if both else None
            if why:
                kept = True
                out.append({"id": q["id"], "from": d["game_id"], "kind": q.get("kind"), "text": q["text"], "cause": q.get("cause"), "why_it_applies": why + (f". It counts when {str(q['applies_when']).rstrip('.')}" if q.get("applies_when") else ""),
                            "status": q.get("status") or "research_only", "key": key, "teams": sorted(teams)})
        if kept:
            src.append({"path": str(f.relative_to(ctx.root)), "made_at": utc(d["final_at"]).isoformat()})
    return out, src


def journal(ctx):
    """Research notes and finished-game records from the Ghost6 journal, as it stood at `as_of`. Reading only: nothing is ingested here."""
    from ghost6.memory import MemoryStore
    s, cut, notes, wide = MemoryStore(), ctx.as_of.isoformat(), [], []
    for r in external_lessons_for(s, (ctx.away, ctx.home), cut):
        b = r["body"]
        teams = set(b.get("teams") or []) | {(b.get("scope") or {}).get("team")} - {None}
        text = b.get("corrected_distinction") or b.get("claim") or b.get("verified_finding") or b.get("mechanism")
        if not text:
            continue
        row = {"id": str(b.get("lesson_id") or r["key"]), "text": str(text), "found": b.get("supporting_evidence") or b.get("verified_finding"), "caveats": b.get("caveats"), "teams": sorted(teams), "status": b.get("validation_status") or "research_only", "available_at": r["available_at"]}
        (notes if len(teams) <= 5 else wide).append(row | {"why_it_applies": f"{' and '.join(sorted(teams & {ctx.away, ctx.home}))} played in it"})
    games = {}
    for t in (ctx.away, ctx.home):
        seen = {}
        for r in s.query("postgame_experience", key=t, as_of=cut, known_by=cut):
            if r["body"].get("game_id") not in (None, ctx.game_id):
                seen[r["body"]["game_id"]] = {"game_id": r["body"]["game_id"], "learning_status": r["body"].get("learning_status"), "available_at": r["available_at"]}
        games[t] = sorted(seen.values(), key=lambda v: v["available_at"])[-5:]
    return notes, wide, games


def plain(k, v):
    if k == "spread" and isinstance(v, list):
        return f"favored by {v[0]} to {v[1]}" if v[0] >= 0 else f"spread {v[0]} to {v[1]}"
    return f"{NAMES.get(k, k.replace('_', ' '))} is {v if isinstance(v, str) else ' to '.join(map(str, v)) if isinstance(v, list) else v}"


def tested(ctx, brain, fz):
    """Lessons that were measured on past seasons and fit this game, with their verdict."""
    out, players = [], {}
    s = brain.get("situations") or {}
    asked = {q["id"]: q for q in s.get("tested", [])}
    for f in s.get("fits", []):
        if f["game_id"] == ctx.game_id:
            q = asked.get(f["id"], {})
            out.append({"id": f["id"], "from": f["from"], "text": f"{q.get('question', f['id'])} {f['use']}", "verdict": f["verdict"], "trust": f["verdict"] in PROVEN, "teams": [f["team"]], "why_it_applies": f"{f['team']} against {f['opp']} is the same kind of game: " + ", ".join(plain(k, v) for k, v in (q.get("when") or {}).items())})
    known = {q["id"]: q for q in (brain.get("reason") or {}).get("lessons", [])}
    rows = [r for r in (fz or {}).get("players", []) if r.get("line") and r["market"] in ("rec_yds", "rush_yds")]
    for i, fits, say in (("line_jump_breakout", lambda r: r["usual"] > 0 and r["line"] >= JUMP * r["usual"], lambda r: f"the line {r['line']:g} is {r['line'] / r['usual']:.1f} times his usual {r['usual']:g}"),
                         ("line_far_above_us", lambda r: r["projection"] > 0 and r["line"] >= FAR * r["projection"], lambda r: f"the line {r['line']:g} is {r['line'] / r['projection']:.1f} times our {r['projection']:g}")):
        hit, q = [r for r in rows if fits(r)], known.get(i)
        if not q or not hit:
            continue
        ok = q["verdict"] in PROVEN
        out.append({"id": i, "from": q["from"], "text": q["lesson"], "verdict": q["verdict"], "trust": ok, "teams": sorted({r["team"] for r in hit}), "why_it_applies": "; ".join(f"{r['player']}: {say(r)}" for r in hit)})
        n = known.get("far_line_is_not_a_bet")
        if i == "line_far_above_us" and n:
            out.append({"id": n["id"], "from": n["from"], "text": n["lesson"], "verdict": n["verdict"], "trust": n["verdict"] in PROVEN, "teams": out[-1]["teams"], "why_it_applies": "Same players"})
        for r in hit:
            players.setdefault(who(r["team"], r["player"]), []).append({"says": "up" if ok else "note", "kind": "lesson", "strength": .5 if ok else .3, "markets": [r["market"]], "text": f"{q['lesson']} Here {say(r)}. Tested: {q['verdict'].lower()}"})
    return out, players


def roles(ctx, recall):
    """Receiver roles this defense has let beat their own norm, from the saved pregame recall."""
    players, out = {}, []
    for s in recall.get("sides", []):
        c = s.get("defense_role_recall") or {}
        for r in c.get("recalled", []):
            if r.get("this_week_player") and r.get("mean_vs_norm") is not None:
                w = f"{s['defense']} let the {r['role']} finish {r['mean_vs_norm']:+.0f} yards against his own norm, above it in {r['games_over_norm']} games"
                out.append({"id": f"role-{s['defense']}-{r['role']}", "from": f"{s['defense']} last 5 games", "text": w, "verdict": "NOT PROVEN", "trust": False, "teams": [s["defense"]], "why_it_applies": f"{r['this_week_player']} is the {r['role']} for {s['offense']}"})
                players.setdefault(who(s["offense"], r["this_week_player"]), []).append({"says": "up" if r["mean_vs_norm"] > 0 else "down", "kind": "role_recall", "strength": round(min(.5, abs(r["mean_vs_norm"]) / 60), 2), "markets": ["rec_yds", "receptions"], "text": w})
        if (s.get("qb_continuity") or {}).get("changed_in_last_3"):
            out.append({"id": f"qb-change-{s['offense']}", "from": "last 3 games", "text": f"{s['offense']} changed quarterbacks in its last 3 games ({', '.join(s['qb_continuity']['recent_starters'])}), so recent receiver numbers came from more than one passer", "verdict": "FACT", "trust": True, "teams": [s["offense"]], "why_it_applies": "It changes what the recent averages mean"})
    return out, players


def warnings(ctx, brain, lineup, root):
    """Our own past mistakes, only the ones this game could repeat."""
    m = {x["id"]: x for x in json.loads((Path(root) / MISTAKES).read_text())}
    d, why = lineup.get("data") or {}, {}
    if d.get("questionable"):
        why["M3"] = f"{', '.join(p['name'] for p in d['questionable'])} not settled yet"
    if lineup.get("missing"):
        why["M4"] = f"something is missing now: {'; '.join(lineup['missing'])}"
    if (ctx.kickoff_utc - ctx.as_of).total_seconds() <= 6 * 3600:
        why["M8"] = "kickoff is near"
    return [{"id": i, "text": m[i]["rule"], "what_happened": m[i]["what_happened"], "why_it_applies": w} for i, w in why.items() if i in m]


def build(ctx):
    lineup, missing, sources = ctx.prior.get("lineup") or {}, [], []
    r = roster(ctx)
    r = r[r.team.isin([ctx.away, ctx.home])]
    names = {who(p.team, p.full_name): {p.team} for p in r.itertuples()}
    ours, src = our_games(ctx, names)
    sources += src
    notes, wide, games, players = [], [], {}, {}
    if Path(ctx.root).resolve() == Path(__file__).resolve().parents[1]:
        notes, wide, games = journal(ctx)
        sources.append({"path": "research/ghost6_state/journal", "rows_used": f"known before {ctx.as_of:%Y-%m-%d %H:%MZ}"})
    fz, _ = frozen(ctx)
    brain, s = saved(ctx, BRAIN, "at")
    fits = []
    if brain:
        sources.append(s)
        fits, players = tested(ctx, brain, fz)
    else:
        missing.append(s)
    recall, s = saved(ctx, f"research/pregame_recall/{ctx.season}_wk{ctx.week:02d}/{ctx.game_id}.json")
    if recall:
        sources.append(s)
        a, b = roles(ctx, recall)
        fits += a
        for k, v in b.items():
            players.setdefault(k, []).extend(v)
    else:
        missing.append(s)
    ids = {q["id"] for q in ours}
    notes = [n for n in notes if n["id"] not in ids and n["text"] not in {q["text"] for q in ours}]
    for q in ours:
        if q["key"]:
            players.setdefault(q["key"], []).append({"says": "note", "kind": "lesson", "strength": .4, "text": f"{q['text']} (from {q['from']})"})
    warn = warnings(ctx, brain, lineup, ctx.root)
    summary = [f"From week {int(q['from'][5:7])}, {q['from'][8:].replace('_', ' at ')}: {q['text'].rstrip('.')}. It applies because {q['why_it_applies'].rstrip('.')}." for q in ours[:6]]
    summary += [f"{q['text'].rstrip('.')}. {q['why_it_applies'].rstrip('.')}. " + ("This is a fact, not a forecast." if q["verdict"] == "FACT" else "It held up when tested." if q["trust"] else f"{q['verdict'].capitalize()}, so do not lean on it.") for q in fits]
    if notes:
        summary.append(f"{len(notes)} saved research notes are about these teams. None carries weight in a projection.")
    if wide:
        summary.append(f"Ideas already tested on every team and not to be used here: {len([w for w in wide])}, such as records against the spread and first-quarter scoring.")
    summary += [f"Watch out ({w['why_it_applies']}): {w['text']}" for w in warn]
    if not ours:
        summary.insert(0, "No lesson from our own graded games is about these teams yet.")
    data = {"our_lessons": ours, "tested": fits, "notes": notes, "league_wide": wide, "past_games": games, "warnings": warn}
    return result("memory", "PARTIAL" if missing else "OK", summary, players, data=data, sources=sources, missing=missing)
