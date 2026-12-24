"""Postgame decision learning: what each stage of a frozen pregame run got right and wrong.

    python -m engines.intelligence.learn grade --run <run folder> [--write]
    python -m engines.intelligence.learn pending --season 2026 --write      # every finished game with an ungraded run
    python -m engines.intelligence.learn summary --season 2026 [--write]

The pregame run is only read. Its receipts must still verify, and nothing is ever written inside it. Results go to
research/learning_state/decision_learning/, which the production job saves. A run built after kickoff is graded as
RETROSPECTIVE and never counted. A single result proves nothing, so each finding is an observation: it cannot change
a model, a lesson or a weight. Accepting or rejecting a pick is judged only on what the run knew before kickoff.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from engines.intelligence import contract as C, pipeline
from engines.intelligence.contract import After as A, Stage as S

ROOT = Path(__file__).resolve().parents[2]
STORE = "research/learning_state/decision_learning"
SCHEMA = "ghost6-decision-learning/1"
ERRORS = ("game_script", "coaching", "opportunity", "efficiency", "personnel", "historical_lesson_application", "simulation",
          "probability_calibration", "eligibility_decision", "exposure_assessment", "unpredictable_in_game_event")
VOLUME = {"receptions": "targets", "rec_yds": "targets", "rush_yds": "carries", "pass_yds": "pass_att", "rush_rec_yds": "touches"}
YARDS = ("rec_yds", "rush_yds", "rush_rec_yds", "pass_yds")


def snap_shares(season):
    try:
        from postgame_review.boxscore import snap_share
        d = snap_share(season)
        return {(r.week, r.player_id): r.snap_pct for r in d.itertuples()}
    except (FileNotFoundError, KeyError, ImportError):
        return {}


def actuals(hist, game_id, snaps=None):
    """Team and player results from the pinned play-by-play, or None when the game is not in it yet."""
    t = hist.teams[hist.teams.game_id == game_id]
    if len(t) != 2:
        return None
    p = hist.players[hist.players.game_id == game_id]
    d = hist.plays[hist.plays.game_id == game_id]
    long = d.groupby("receiver_player_id").receiving_yards.max().to_dict()
    for k, v in d.groupby("rusher_player_id").rushing_yards.max().to_dict().items():
        long[k] = max(v, long.get(k, 0) if long.get(k, 0) == long.get(k, 0) else 0)
    season, week = int(t.season.iloc[0]), int(t.week.iloc[0])
    snaps = snap_shares(season) if snaps is None else snaps
    known = any(k[0] == week for k in snaps)
    keep = ("targets", "receptions", "rec_yds", "carries", "rush_yds", "pass_att", "pass_yds", "rush_rec_yds")
    return {"season": season, "week": week, "snaps_known": known, "snaps": {k[1]: v for k, v in snaps.items() if k[0] == week},
            "teams": {r.team: {"margin": float(r.margin), "pass_att": int(r.att), "targets": int(r.tgt), "carries": int(r.car), "pass_yds": float(r.pass_yds)} for r in t.itertuples()},
            "players": {r["player_id"]: {k: float(r[k]) for k in keep} | {"touches": float(r["targets"] + r["carries"]), "longest": float(np.nan_to_num(long.get(r["player_id"], 0)))} for r in p.to_dict("records")}}


def outside(x, lo, hi):
    return -1 if x < lo else 1 if x > hi else 0


def classify(row, act, team, who, vol, script):
    """Why one forecast missed, in a fixed order. The order matters: volume explains yards, not the reverse."""
    if not who["played"]:
        return "personnel"
    if who["qb_changed"] and row["market"] in ("pass_yds", "pass_att", "rec_yds", "receptions", "targets"):
        return "personnel"
    y = act[row["market"]]
    high = y > row["p90"]
    if vol:
        side = outside(act[vol["name"]], vol["p10"], vol["p90"])
        if side:
            if script["surprise"] and script["direction"].get(vol["name"]) == side:
                return "game_script"
            if script["coaching"].get(vol["name"]) == side:
                return "coaching"
            return "opportunity"
    if row["market"] in YARDS and high and act["longest"] >= 40 and y - act["longest"] <= row["p90"]:
        return "unpredictable_in_game_event"
    return "efficiency"


def grade(run, hist=None, snaps=None, root=ROOT, published=None):
    """The whole review of one stored run. `published` overrides the durable-branch check in tests."""
    from engines.intelligence import history
    from ghost6.schedule import catalog
    from engines.intelligence.stages import _utc
    run = Path(run)
    bad = pipeline.audit(run)
    if bad:
        raise C.IntelligenceGateError("the original run no longer verifies: " + "; ".join(bad[:3]))
    rs = C.load_receipts(run)
    if len(rs) != len(C.DECISION_CHAIN):
        raise C.IntelligenceGateError("the original run stopped before the decision stages")
    m = json.loads((run / "manifest.json").read_text())
    gid = rs[0].game_id
    act = actuals(hist or history.load(), gid, snaps)
    if act is None:
        return None
    kickoff = m.get("kickoff_utc") or getattr(catalog().get(gid), "kickoff_utc", None)
    before = bool(kickoff) and _utc(m["created_at"]) < _utc(kickoff) and max(_utc(r.executed_at) for r in rs) < _utc(kickoff)
    durable = published if published is not None else pipeline.authenticate(run, root)
    g = lambda s: pipeline.stage_data(run, s)
    opp, rows, rec, elig, expo, scr = g(S.OPPORTUNITY), g(A.ANALYST)["projections"], g(A.RECONCILIATION), g(A.ELIGIBILITY), g(A.EXPOSURE), g(S.SCRIPT)
    pers = g(S.PERSONNEL)
    zero = dict.fromkeys(("targets", "receptions", "rec_yds", "carries", "rush_yds", "pass_att", "pass_yds", "rush_rec_yds", "touches", "longest"), 0.0)
    shares = {(r["player_id"]): r for t in opp["teams"].values() for r in t["players"]}

    # teams: script, coaching, volume
    teams, script = {}, {}
    for t, x in opp["teams"].items():
        a, s = act["teams"][t], scr["teams"][t]
        fav = s["favored_by"]
        off = a["margin"] - fav
        rate = a["pass_att"] / max(a["pass_att"] + a["carries"], 1)
        want = x["team_pass_attempts"]["mean"] / (x["team_pass_attempts"]["mean"] + x["team_carries"]["mean"])
        surprise = abs(off) >= 14
        lean = 1 if rate - want > .1 else -1 if rate - want < -.1 else 0
        qbs = [(r["player_id"], act["players"].get(r["player_id"], zero)["pass_att"]) for r in rows if r["team"] == t and r["market"] == "pass_att"]
        thrown = max((q for _, q in qbs), default=0)
        script[t] = {"surprise": surprise, "direction": {"carries": 1 if off > 0 else -1, "targets": -1 if off > 0 else 1, "pass_att": -1 if off > 0 else 1, "touches": 0},
                     "coaching": {} if surprise else {"targets": lean, "pass_att": lean, "carries": -lean}, "qb_changed": bool(qbs) and thrown < .5 * a["pass_att"]}
        teams[t] = {"expected_margin": fav, "actual_margin": a["margin"], "script_surprise": surprise, "expected_pass_share": round(want, 3), "actual_pass_share": round(rate, 3), "pass_share_surprise": lean != 0,
                    "expected_quarterback_threw_most_passes": not script[t]["qb_changed"],
                    "pass_attempts": _team(x["team_pass_attempts"], a["pass_att"]), "targets": _team(x["team_targets"], a["targets"]), "carries": _team(x["team_carries"], a["carries"])}

    # players: every forecast against its result
    by = {(r["player_id"], r["market"]): r for r in rows}
    sims = {(r["player_id"], r["market"]): r for r in rec["rows"]}
    out = []
    for r in rows:
        pid, k = r["player_id"], r["market"]
        a = act["players"].get(pid)
        played = a is not None or (not act["snaps_known"]) or pid in act["snaps"]
        a = a or zero
        if k not in a:
            continue
        name = VOLUME.get(k)
        v = by.get((pid, name)) if name and name != "touches" else None
        vol = {"name": name, "p10": v["p10"], "p90": v["p90"]} if v else {"name": k, "p10": r["p10"], "p90": r["p90"]} if k in ("targets", "carries", "pass_att") else None
        s = sims.get((pid, k), {}).get("mean", {})
        line = {"player_id": pid, "player": r["player"], "team": r["team"], "market": k, "played": played, "actual": a[k], "analyst_mean": r["mean"], "error": round(a[k] - r["mean"], 2) if played else None,
                "inside_p10_p90": bool(r["p10"] <= a[k] <= r["p90"]) if played else None, "simulation_errors": {n: round(a[k] - x, 2) for n, x in s.items() if n != "analyst" and x is not None} if played else {}}
        line["tiny_role"] = r["p90"] == 0                  # a player nobody expected to touch the ball teaches nothing by one touch
        if not line["tiny_role"] and (not played or not line["inside_p10_p90"]):
            line["error_type"] = classify(r, a, r["team"], {"played": played, "qb_changed": script[r["team"]]["qb_changed"]}, vol, script[r["team"]])
        out.append(line)
    done = [x for x in out if x["played"] and not x["tiny_role"]]

    # decisions: judged on pregame evidence, with the result shown beside it
    won = {}
    decisions = []
    for d in elig["decisions"]:
        x = next((o for o in out if (o["player_id"], o["market"]) == (d["player_id"], d["market"])), None)
        if x is None or not x["played"] or x["actual"] == d["line"]:
            continue
        w = won[d["pick_id"]] = bool((x["actual"] > d["line"]) == (d["side"] == "over"))
        decisions.append({"pick_id": d["pick_id"], "status": d["status"], "won": w, "verdict": judge(d, w), "reason_codes": d["reason_codes"]})
    flagged, unflagged = [], []
    for p in expo["pairs"]:
        a, b = p["picks"]
        if a in won and b in won and not won[a] and not won[b]:
            (flagged if p["shared_assumptions"] else unflagged).append([a, b])
    short = [i for i in expo["shortlist"] if i in won]
    cal = [(d["estimated_chance"], won[d["pick_id"]]) for d in elig["decisions"] if d["pick_id"] in won and d.get("estimated_chance") is not None]

    kinds = Counter(x["error_type"] for x in out if "error_type" in x)
    kinds["simulation"] = sum(1 for x in done if x["inside_p10_p90"] and len(x["simulation_errors"]) == 3 and all(abs(e) > 1.5 * abs(x["error"]) and abs(e) > _width(by[(x["player_id"], x["market"])]) for e in x["simulation_errors"].values()))
    kinds["eligibility_decision"] = sum(d["verdict"] in ("FALSE_ACCEPTANCE", "FALSE_REJECTION") for d in decisions)
    kinds["exposure_assessment"] = len(unflagged)
    lessons = g(S.RECALL)["authorized"]
    stat = lambda xs: {"n": len(xs), "mae": round(float(np.mean(np.abs(xs))), 2), "bias": round(float(-np.mean(xs)), 2)} if len(xs) else {"n": 0}
    markets = sorted({x["market"] for x in done})
    record = {"schema": SCHEMA, "game_id": gid, "run_id": m["run_id"], "intelligence_run_id": rs[0].run_id, "chain_head": C.receipt_hash(rs[-1]), "manifest_sha256": C.digest((run / "manifest.json").read_bytes()),
              "classification": "ORIGINAL_PREGAME" if before and durable == "MATCH" else "UNPUBLISHED_PREGAME" if before else "RETROSPECTIVE", "counts_toward_learning": before and durable == "MATCH", "kickoff_utc": str(kickoff), "durable_copy": durable,
              "teams": teams, "errors_by_type": {k: int(kinds.get(k, 0)) for k in ERRORS},
              "not_measurable_from_one_game": {"probability_calibration": "needs many games; the paired chances and results are stored below", "historical_lesson_application": "no lesson was allowed to change a number" if not lessons else f"{len(lessons)} lessons changed numbers"},
              "accuracy": {k: {"analyst": stat([x["error"] for x in done if x["market"] == k]), "coverage_p10_p90": round(float(np.mean([x["inside_p10_p90"] for x in done if x["market"] == k])), 2),
                               **{n: stat([x["simulation_errors"][n] for x in done if x["market"] == k and n in x["simulation_errors"]]) for n in ("mc", "gr", "sp")}} for k in markets},
              "calibration_pairs": [[round(p, 3), int(w)] for p, w in cal], "brier": round(float(np.mean([(p - w) ** 2 for p, w in cal])), 4) if cal else None,
              "decisions": {"judged": len(decisions), "by_status": dict(Counter(d["status"] for d in decisions)), "by_verdict": dict(Counter(d["verdict"] for d in decisions)), "won_by_status": {k: round(float(np.mean([d["won"] for d in decisions if d["status"] == k])), 3) for k in {d["status"] for d in decisions}}},
              "exposure": {"shortlist_judged": len(short), "shortlist_won": sum(won[i] for i in short), "pairs_lost_together_with_a_shared_assumption": len(flagged), "pairs_lost_together_without_one": len(unflagged)},
              "phases": phases(rs, teams, out, done, decisions, pers), "players": out, "decision_rows": decisions,
              "status": "OBSERVATION_ONLY", "may_change_models_or_lessons": False}
    return record


def _team(q, x):
    return {"projected": q["mean"], "p10": q["p10"], "p90": q["p90"], "actual": x, "inside": bool(q["p10"] <= x <= q["p90"])}


def _width(r):
    return (r["p90"] - r["p10"]) / 2


def judge(d, won):
    """A loss is not a bad decision and a win is not a missed one. Only pregame evidence decides."""
    if d["status"] == "ELIGIBLE":
        if won:
            return "ACCEPTED_AND_WON"
        warned = bool(d["reason_codes"]) or bool(((d.get("evidence") or {}).get("history") or {}).get("challenges"))
        return "FALSE_ACCEPTANCE" if warned else "ACCEPTED_AND_LOST_WITHOUT_WARNING"
    if not won:
        return "NOT_ACCEPTED_AND_LOST"
    from rico_slips.eligibility import REJECT, REVIEW
    football = [c for c in d["reason_codes"] if c in REJECT | REVIEW]
    return "NOT_ACCEPTED_FOR_A_STATED_REASON" if football else "BLOCKED_ONLY_FOR_MISSING_PROOF" if d["status"] == "BLOCKED" else "FALSE_REJECTION"


def phases(rs, teams, out, done, decisions, pers):
    """One finding per stage: what it said, and whether the game can judge it."""
    miss = [x for x in out if "error_type" in x]
    vol = [x for x in done if x["market"] in ("targets", "carries")]
    say = {S.PERSONNEL: f"{sum(x['error_type'] == 'personnel' for x in miss)} forecasts missed on who played", S.SCRIPT: "; ".join(f"{t}: expected {v['expected_margin']:+.1f}, got {v['actual_margin']:+.0f}" for t, v in teams.items()),
           S.COACHING: "; ".join(f"{t}: pass share {v['expected_pass_share']:.0%} expected, {v['actual_pass_share']:.0%} actual" for t, v in teams.items()),
           S.OPPORTUNITY: f"{sum(x['inside_p10_p90'] for x in vol)} of {len(vol)} target and carry forecasts landed in range", A.ANALYST: f"{sum(x['inside_p10_p90'] for x in done)} of {len(done)} forecasts landed in range",
           A.ELIGIBILITY: f"{len(decisions)} priced options judged", A.SIMULATIONS: "errors by method are under accuracy"}
    return {r.stage.value: {"evidence_was_complete": r.evidence_complete, "missing": list(r.missing_evidence)[:5], "finding": say.get(r.stage, "context stage: it changed no number, so one game cannot grade it")} for r in rs}


def target(rec, root=ROOT):
    return Path(root) / STORE / rec["game_id"] / f"{rec['run_id']}.json"


def save(rec, root=ROOT):
    """Write-once. A second grading of the same run must say the same thing or it is refused."""
    p, raw = target(rec, root), C.canonical(rec)
    if p.is_file() and p.read_bytes() != raw:
        raise C.IntelligenceGateError(f"{p.name} is already graded with a different result")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw)
    return p


def summary(season, root=ROOT):
    """Totals over original pregame runs only, newest run per game."""
    recs = {}
    for p in sorted((Path(root) / STORE).glob(f"{season}_*/*.json")):
        d = json.loads(p.read_text())
        if d["counts_toward_learning"]:
            recs[d["game_id"]] = d
    tot = Counter()
    for d in recs.values():
        tot.update(d["errors_by_type"])
    pairs = [p for d in recs.values() for p in d["calibration_pairs"]]
    return {"schema": SCHEMA + "-summary", "season": season, "games": len(recs), "errors_by_type": dict(tot), "priced_options": len(pairs), "brier": round(float(np.mean([(p - w) ** 2 for p, w in pairs])), 4) if pairs else None,
            "verdicts": dict(sum((Counter(d["decisions"]["by_verdict"]) for d in recs.values()), Counter())), "status": "OBSERVATION_ONLY", "note": "too few games to change anything" if len(recs) < 50 else "review with a chronological test before changing anything"}


def pending(season, root=ROOT, first_week=16):
    """Grade the newest durable full-intelligence run of each finished game that has not been graded."""
    from engines.intelligence import history
    from tools import ghost6_game_bundle as B
    h = history.load()
    games = sorted(h.teams[(h.teams.season == season) & (h.teams.week >= first_week)].game_id.unique())
    done, skipped = [], {}
    for gid in games:
        try:
            B.fetch(gid)
        except Exception as exc:            # no saved run, or no network: say so and go on
            skipped[gid] = f"no durable run: {type(exc).__name__}"
        have = [r for r in B.runs(gid, root) if "-pregame-" in r.name and (r / "intelligence/receipts.json").is_file()]
        if not have:
            skipped.setdefault(gid, "no full-intelligence pregame run")
            continue
        skipped.pop(gid, None)
        if (Path(root) / STORE / gid / f"{have[-1].name}.json").is_file():
            continue
        try:
            save(grade(have[-1], h, root=root), root)
            done.append(gid)
        except (C.IntelligenceGateError, KeyError, ValueError) as exc:
            skipped[gid] = f"{type(exc).__name__}: {exc}"
    return {"finished_games": len(games), "graded_now": done, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["grade", "pending", "summary"])
    ap.add_argument("--run")
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "grade":
        rec = grade(a.run)
        if rec is None:
            print("NOT_PLAYED_YET: the pinned play-by-play has no result for this game")
            return 4
        print(json.dumps({k: rec[k] for k in ("game_id", "run_id", "classification", "teams", "errors_by_type", "accuracy", "decisions", "exposure")}, indent=1))
        if a.write:
            print(save(rec))
        return 0
    if a.cmd == "pending":
        print(json.dumps(pending(a.season), indent=1))
    s = summary(a.season)
    print(json.dumps(s, indent=1))
    if a.write:
        p = ROOT / STORE / f"summary_{a.season}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(s, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
