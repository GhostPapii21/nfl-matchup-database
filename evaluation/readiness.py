"""Honest readiness evaluation for NFL-49 (four pillars) and NFL-56 (source-of-truth criteria), plus Rico's
market-readiness rule. REPORT ONLY: it never writes known_flags, never sets projection_ready, never changes a model.

  python -m evaluation.readiness            # prints the report
  python -m evaluation.readiness --write    # also writes evaluation/READINESS_REPORT.{json,md}

Market rule (Rico): a market goes live only with 30+ real-price graded spots on games the model never saw,
at least +3 points over break-even, a 95% CI on the edge above zero, and at least 4 distinct weeks.
  * spot      = a grading/results/<game>.jsonl row of kind flagged_prop or team_market with result win/loss
                (pushes and 'unknown' excluded) joined to the selected protocol LOCK, exact
                pregame packet/selection/quote, and reproducible final result
  * never saw = weeks >= HOLDOUT_FIRST_WEEK (the protocol says weeks 1-9 of 2026 were seen during development)
  * edge      = mean(win - break_even), in points; CI = percentile bootstrap, 20,000 resamples, seed 0
Every number in the report is computed from committed files and cites them; missing data is 'unknown', never 0.
"""
from __future__ import annotations

import argparse, json, math, random, re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "grading" / "results"
HOLDOUT_FIRST_WEEK = 10
RULE = {"min_spots": 30, "min_edge_points": 3.0, "ci_lower_above": 0.0, "min_weeks": 4}
# Pilot tier (Rico, 2026-12-21, refs NFL-49): capped small-stake tier below full live sizing.
PILOT_RULE = {"min_spots": 30, "min_edge_points": 2.0, "ci90_lower_above": 0.0, "min_weeks": 3}
TIERS = ("full_live", "pilot", "fail")


def _utc(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def break_even(american: float) -> float:
    return 100 / (american + 100) if american > 0 else -american / (-american + 100)


def week_of(game_id: str):
    m = re.match(r"^\d{4}_(\d{2})_", game_id or "")
    return int(m.group(1)) if m else None


def market_of(r: dict) -> str:
    if r.get("kind") == "team_market":
        return "team:" + str(r.get("market_type"))
    return "prop:" + str(r.get("market_type"))


def spots(results_dir: Path = RESULTS):
    out, excluded = [], {"push_or_unknown": 0, "no_real_price": 0, "price_after_kickoff": 0, "seen_week": 0}
    for f in sorted(results_dir.glob("*.jsonl")):
        if f.name.endswith(".research.jsonl"):
            continue
        for line in f.read_text().splitlines():
            r = json.loads(line)
            if r.get("kind") not in ("flagged_prop", "team_market"):
                continue
            if r.get("result") not in ("win", "loss"):
                excluded["push_or_unknown"] += 1; continue
            bp = r.get("bet_price") or {}
            price = bp.get("value")
            if not isinstance(price, (int, float)) or abs(price) < 100:
                excluded["no_real_price"] += 1; continue
            pulled, ko = _utc(bp.get("pulled_utc")), _utc(r.get("kickoff_utc"))
            if pulled is None or ko is None or pulled >= ko:
                excluded["price_after_kickoff"] += 1; continue
            wk = week_of(r.get("game_id"))
            if wk is None or wk < HOLDOUT_FIRST_WEEK:
                excluded["seen_week"] += 1; continue
            out.append({"game_id": r["game_id"], "week": wk, "market": market_of(r), "win": r["result"] == "win",
                        "price": price, "break_even": break_even(price), "price_source": bp.get("source"),
                        "price_pulled_utc": bp.get("pulled_utc"), "file": f"grading/results/{f.name}"})
    return out, excluded


def _game_boot_ci(clusters, n=20000, seed=0, alphas=(0.025,)):
    """Resample whole games; keep the spot-weighted denominator for each draw.

    Returns (low, high) for a single alpha, or a list of (low, high) for several alphas,
    all from the same seeded resamples so the 90% and 95% intervals are consistent.
    """
    totals = [(math.fsum(v), len(v)) for _, v in sorted(clusters.items())]
    k = len(totals)
    if k < 2:
        return (None, None) if len(alphas) == 1 else [(None, None)] * len(alphas)
    rng = random.Random(seed)
    means = []
    for _ in range(n):
        numerator, denominator = 0.0, 0
        for _ in range(k):
            subtotal, count = totals[rng.randrange(k)]
            numerator += subtotal
            denominator += count
        means.append(numerator / denominator)
    means.sort()
    out = [(means[int(a * n)], means[int((1 - a) * n) - 1]) for a in alphas]
    return out[0] if len(alphas) == 1 else out

def market_table(sp):
    by = {}
    for s in sp:
        by.setdefault(s["market"], []).append(s)
    by["ALL"] = list(sp)
    rows = []
    for m, ss in sorted(by.items()):
        n = len(ss)
        diffs = [(1.0 if s["win"] else 0.0) - s["break_even"] for s in ss]
        edge = 100 * sum(diffs) / n if n else None
        by_game = {}
        for spot, delta in zip(ss, diffs):
            by_game.setdefault(spot["game_id"], []).append(delta)
        (lo, hi), (lo90, hi90) = _game_boot_ci(by_game, alphas=(0.025, 0.05))
        weeks = sorted({s["week"] for s in ss})
        checks = {"spots>=30": n >= RULE["min_spots"],
                  "edge>=+3pts": edge is not None and edge >= RULE["min_edge_points"],
                  "ci_lower>0": lo is not None and lo > RULE["ci_lower_above"],
                  "weeks>=4": len(weeks) >= RULE["min_weeks"]}
        pilot_checks = {"spots>=30": n >= PILOT_RULE["min_spots"],
                        "edge>=+2pts": edge is not None and edge >= PILOT_RULE["min_edge_points"],
                        "ci90_lower>0": lo90 is not None and lo90 > PILOT_RULE["ci90_lower_above"],
                        "weeks>=3": len(weeks) >= PILOT_RULE["min_weeks"]}
        live = m != "ALL" and all(checks.values())
        pilot = m != "ALL" and all(pilot_checks.values())
        tier = "full_live" if live else "pilot" if pilot else "fail"
        rows.append({"market": m, "spots": n, "independent_games": len(by_game), "wins": sum(s["win"] for s in ss),
                     "hit_rate": None if not n else round(sum(s["win"] for s in ss) / n, 4),
                     "mean_break_even": None if not n else round(sum(s["break_even"] for s in ss) / n, 4),
                     "edge_points": None if edge is None else round(edge, 2),
                     "ci95_points": None if lo is None else [round(100 * lo, 2), round(100 * hi, 2)],
                     "ci90_points": None if lo90 is None else [round(100 * lo90, 2), round(100 * hi90, 2)],
                     "weeks": weeks, "checks": checks, "live": live,
                     "pilot_checks": pilot_checks, "tier": tier})
    return rows


def _flags(root):
    return json.loads((root / "known_flags" / "KNOWN_LIMITATIONS.json").read_text())


def pillars(root: Path = ROOT, market_rows=None, evidence=None):
    f = _flags(root)
    proto = json.loads((root / "evaluation" / "PRISTINE_EVALUATION_PROTOCOL.json").read_text())
    src = "known_flags/KNOWN_LIMITATIONS.json"
    p = []
    p1_fail = []
    if f.get("Phase15") != "AUTO":
        p1_fail.append(f"Phase15={f.get('Phase15')!r} ({src})")
    if f.get("quotes") in (None, "NOLINE"):
        p1_fail.append(f"quotes={f.get('quotes')!r} ({src}); no accepted quote feed for scoring")
    p.append({"pillar": "NFL-49 P1 source freshness/completeness", "pass": not p1_fail,
              "evidence": [f"Phase15={f.get('Phase15')!r} ({src})", f"quotes={f.get('quotes')!r} ({src})",
                           "per-game freshness is checked live by pipeline/freshness.py (publisher as-of time, NFL-56)"],
              "blockers": p1_fail})
    p2_fail = []
    if f.get("entrypoint_enforced") is not True:
        p2_fail.append(f"entrypoint_enforced={f.get('entrypoint_enforced')!r}")
    cv = f.get("contaminated_validator")
    if isinstance(cv, dict):   # historical record: blocks only if it was never superseded by a decontaminated validator
        sup = cv.get("superseded_by")
        if not sup or not (root / sup).exists():
            p2_fail.append(f"contaminated validator {cv.get('path')} has no existing decontaminated replacement")
    elif cv not in (None, False):
        p2_fail.append(f"contaminated_validator={cv!r}")
    if not (root / "core/possession_engine_v0/shared_accounting.py").exists():
        p2_fail.append("core/possession_engine_v0/shared_accounting.py missing (SHARED_ACCOUNTING)")
    if "ACCEPTED" not in str((f.get("nfl43") or {}).get("review", "")):
        p2_fail.append("NFL-43 semantics bounds not accepted")
    p.append({"pillar": "NFL-49 P2 integrated sim accounting", "pass": not p2_fail,
              "evidence": [f"entrypoint_enforced={f.get('entrypoint_enforced')!r} ({src})",
                           f"NFL-43 review: {(f.get('nfl43') or {}).get('review', 'unknown')[:90]}",
                           f"still unsupported (bounded, enforced): {(f.get('nfl43') or {}).get('still_unsupported')}",
                           "SHARED_ACCOUNTING: core/possession_engine_v0/shared_accounting.py",
                           f"contaminated validator superseded by {(cv or {}).get('superseded_by') if isinstance(cv, dict) else cv}"],
              "blockers": p2_fail})
    p3_fail = []
    if f.get("calibration_fitted_claim") is not True:
        p3_fail.append(f"calibration_fitted_claim={f.get('calibration_fitted_claim')!r} ({src}); no fitted calibration (NFL-45)")
    live = [r["market"] for r in (market_rows or []) if r["live"] and r["market"] != "ALL"]
    if not live:
        p3_fail.append("no market meets Rico's market-readiness rule (see market table)")
    p.append({"pillar": "NFL-49 P3 calibration evidence", "pass": not p3_fail, "evidence": [f"markets passing rule: {live or 'none'}"],
              "blockers": p3_fail})
    p4_fail = []
    if f.get("full_integration_acceptance") is not True:
        p4_fail.append(f"full_integration_acceptance={f.get('full_integration_acceptance')!r} ({src})")
    if f.get("production_validated") is not True:
        p4_fail.append(f"production_validated={f.get('production_validated')!r} ({src})")
    mc = proto.get("min_coverage", {})
    evidence = evidence or evidence_boundary(root)
    validated_games = evidence.get("pristine_games_scored", 0)
    validated_weeks = evidence.get("pristine_weeks_scored") or []
    if (evidence.get("protocol_validation_error") or
            validated_games < mc.get("games_scored", 30) or len(validated_weeks) < mc.get("weeks", 3)):
        p4_fail.append(f"live protocol-validated pristine coverage games={validated_games}, "
                       f"weeks={validated_weeks}, validation_error={evidence.get('protocol_validation_error')} "
                       f"vs min {mc} (snapshots/*/LOCK.json + SCORE.json)")
    if f.get("pristine_protocol_complete") is not True:
        p4_fail.append(f"pristine_protocol_complete={f.get('pristine_protocol_complete')!r} ({src})")
    p.append({"pillar": "NFL-49 P4 end-to-end acceptance", "pass": not p4_fail, "evidence": [], "blockers": p4_fail})
    return p


def nfl56_criteria(root: Path = ROOT):
    def has(path, *needles):
        fp = root / path
        if not fp.exists():
            return False
        t = fp.read_text(errors="ignore")
        return all(n in t for n in needles)
    c = [
        ("1 runnable phase workflows with explicit MISSING/NOT_YET", has("pipeline/phases.py", "MISSING", "NOT_YET") and
         has(".github/workflows/nfl-gameday-gate.yml", "pipeline.window"),
         "pipeline/phases.py statuses; .github/workflows/nfl-gameday-gate.yml runs python -m pipeline.window",
         "pipeline/workflow_to_install/nfl-source-of-truth.yml is still not installed (workflow changes need Rico)"),
        ("2 news/weather adapters documented with freshness windows", has("docs/DATA_FRESHNESS.md", "Weather", "News"),
         "docs/DATA_FRESHNESS.md (windows) + pipeline/freshness.py POLICY", ""),
        ("2b freshness dated by publisher as-of time", has("pipeline/freshness.py", "source_asof") and (root / "pipeline/source_asof.py").exists(),
         "pipeline/freshness.py + pipeline/source_asof.py", "needs the NFL-56 as-of PR merged"),
        ("3 100k entrypoint exists and fails closed", has("pipeline/sim100k.py", "TRIALS = 100_000", "REFUSED"),
         "pipeline/sim100k.py (no override; G0-G7 gates)", ""),
        ("4 routine bootstrap without continuous sessions", has(".github/workflows/nfl-gameday-gate.yml", "workflow_dispatch") and
         has(".github/workflows/nfl-pregame-packets.yml", "workflow_dispatch"),
         "workflow_dispatch on nfl-gameday-gate.yml / nfl-pregame-packets.yml, dispatched by external cron-job.org jobs "
         "(not verifiable from the repo; last verified dispatch run 44943361282 on main, success)", ""),
        ("5 README distinguishes goal vs current readiness", has("README.md", "goal vs current", "projection_ready"),
         "README.md 'Projection pipeline: goal vs current status (NFL-56)'", ""),
    ]
    return [{"criterion": a, "pass": bool(b), "evidence": e, "note": ("" if b and n.startswith("needs") else n)} for a, b, e, n in c]


def _snapshot_lock_game_ids(root: Path) -> set[str]:
    """Game ids that have at least one committed snapshots/<game>/<lock>/LOCK.json."""
    snaps = root / "snapshots"
    if not snaps.is_dir():
        return set()
    return {p.parent.parent.name for p in snaps.glob("*/*/LOCK.json")}


def _packet_kickoff_utc(packet_dir: Path):
    """Parse pregame packet kickoff (ET wall clock) to UTC; None if unknown."""
    pj = packet_dir / "packet.json"
    if not pj.exists():
        return None
    try:
        g = (json.loads(pj.read_text()).get("game") or {})
    except (json.JSONDecodeError, OSError):
        return None
    date, hhmm = g.get("date"), g.get("kickoff_et")
    if not date or not hhmm:
        return None
    try:
        from zoneinfo import ZoneInfo
        local = datetime.strptime(f"{date} {hhmm}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("America/New_York"))
        return local.astimezone(timezone.utc)
    except Exception:
        return None


def evidence_boundary(root: Path = ROOT, now: datetime | None = None) -> dict:
    """Live boundary derived from protocol-validated LOCK/SCORE evidence + packet dirs.

    Draft PRs and price-freeze directories never count. Arithmetic is recomputed each run so new
    Week 12/13 LOCKs cannot leave a stale hard-coded coverage ceiling in a regenerated report.
    """
    now = now or datetime.now(timezone.utc)
    ev = json.loads((root / "evaluation" / "EVALUATION.json").read_text())
    proto = json.loads((root / "evaluation" / "PRISTINE_EVALUATION_PROTOCOL.json").read_text())
    need = proto.get("min_coverage") or {"games_scored": 30, "weeks": 3}
    # Revalidate the committed ledger against the actual current LOCK/SCORE files.
    # This catches a changed input hash, after-kickoff lock, duplicate game lock,
    # or protocol-freeze mismatch instead of allowing a stale EVALUATION.json
    # count to inflate the live boundary.
    from evaluation import protocol as pristine_protocol
    protocol_error = None
    try:
        validated = pristine_protocol.evaluate(root)
    except (OSError, ValueError, KeyError, SystemExit) as exc:
        validated = {"games": []}
        protocol_error = f"{type(exc).__name__}: {exc}"
    scored = [g for g in (validated.get("games") or []) if g.get("status") == "SCORED"]
    scored_ids = sorted({g["game_id"] for g in scored if g.get("game_id")})
    stored_scored_ids = sorted({g["game_id"] for g in (ev.get("games") or [])
                                if g.get("status") == "SCORED" and g.get("game_id")})
    ledger_only_ids = sorted(set(stored_scored_ids) - set(scored_ids))
    validated_only_ids = sorted(set(scored_ids) - set(stored_scored_ids))
    n_scored = len(scored_ids)
    weeks_scored = sorted({gid.split("_")[1] for gid in scored_ids if len(gid.split("_")) > 1})
    lock_ids = _snapshot_lock_game_ids(root)
    snap_weeks = sorted({gid.split("_")[1] for gid in lock_ids if len(gid.split("_")) > 1})

    pkt_root = root / "pregame" / "packets"
    w12_packets = sorted(p.name for p in pkt_root.glob("2026_12_*") if p.is_dir()) if pkt_root.is_dir() else []
    w12_locked = sorted(gid for gid in w12_packets if gid in lock_ids)
    w12_scored = sorted(gid for gid in scored_ids if gid.startswith("2026_12_"))
    remaining_eligible, remaining_post_kickoff = [], []
    for gid in w12_packets:
        if gid in lock_ids:
            continue
        ko = _packet_kickoff_utc(pkt_root / gid)
        if ko is not None and ko <= now:
            remaining_post_kickoff.append(gid)
        else:
            remaining_eligible.append(gid)
    ceiling = n_scored + len(remaining_eligible)
    shortfall = max(0, int(need.get("games_scored", 30)) - ceiling)
    freeze_dirs = 0
    fr = root / "pregame" / "price_freezes"
    if fr.is_dir():
        freeze_dirs = sum(1 for p in fr.iterdir() if p.is_dir())

    parts = [
        f"Holdout coverage is current protocol-validated unique SCORED games from snapshots/*/*/LOCK.json "
        f"and SCORE.json: {n_scored} scored, weeks {weeks_scored}.",
        f"Committed snapshot LOCKs cover weeks {snap_weeks or '[]'} ({len(lock_ids)} game ids).",
        f"Week 12 pregame packets on this tree: {len(w12_packets)}; with LOCK: {len(w12_locked)}; "
        f"already scored: {len(w12_scored)}.",
        "Price-freeze directories and open draft PRs never count toward pristine coverage.",
    ]
    if remaining_post_kickoff:
        parts.append(
            f"{len(remaining_post_kickoff)} Week 12 packet(s) already past kickoff without a LOCK "
            f"({', '.join(remaining_post_kickoff)}) — cannot be added retroactively."
        )
    if remaining_eligible:
        parts.append(
            f"{len(remaining_eligible)} Week 12 packet(s) still pre-kickoff without a LOCK; "
            f"each still needs final inactives/quote freshness and a valid 100k LOCK. "
            f"Ceiling if all lock and score: {n_scored}+{len(remaining_eligible)}={ceiling}."
        )
    else:
        parts.append("No remaining pre-kickoff Week 12 packets without a LOCK on this tree.")
    if shortfall > 0:
        parts.append(
            f"Even at that ceiling, shortfall vs min_coverage {need} is {shortfall} game(s) — "
            f"later-week eligible LOCKs (e.g. Week 13+) are still required."
        )
    else:
        parts.append(f"Ceiling {ceiling} meets games_scored floor {need.get('games_scored')}; week floor still checked separately.")
    if protocol_error:
        parts.append(f"Protocol evidence validation failed ({protocol_error}); validated game count is fail-closed.")
    if ledger_only_ids or validated_only_ids:
        parts.append("Stored EVALUATION.json differs from live protocol validation; unvalidated stored rows do not count.")
    parts.append("All readiness flags stay fail-closed.")

    return {
        "elected_scored_locks": scored,
        "evaluated_from": "live evaluation.protocol validation of snapshots/*/LOCK.json + SCORE.json, plus pregame/packets",
        "derived_live": True,
        "protocol_validation_error": protocol_error,
        "pristine_games_scored": n_scored,
        "pristine_weeks_scored": weeks_scored,
        "pristine_scored_game_ids": scored_ids,
        "stored_evaluation_scored_game_ids": stored_scored_ids,
        "stored_evaluation_only_game_ids_rejected": ledger_only_ids,
        "live_validated_only_game_ids": validated_only_ids,
        "snapshot_lock_game_ids": sorted(lock_ids),
        "snapshot_lock_weeks": snap_weeks,
        "w12_packet_count": len(w12_packets),
        "w12_packet_ids": w12_packets,
        "w12_with_lock": w12_locked,
        "w12_scored": w12_scored,
        "w12_remaining_eligible": remaining_eligible,
        "w12_remaining_post_kickoff": remaining_post_kickoff,
        "price_freeze_dir_count": freeze_dirs,
        "coverage_ceiling_if_remaining_w12_lock": ceiling,
        "min_coverage": need,
        "shortfall_vs_min_games_at_ceiling": shortfall,
        "open_draft_prs_do_not_count": True,
        "price_freezes_do_not_count": True,
        "pristine_requires": "snapshots/<game_id>/<lock>/LOCK.json scored under the frozen protocol "
                             "(pre-kickoff, n=100000, code_dirty=false, asof_checks=PASS, intact file hashes, SCORE.json)",
        "note": " ".join(parts),
    }


def evaluate(root: Path = ROOT, results_dir: Path | None = None):
    from evaluation.market_evidence import collect
    results = results_dir or root / "grading" / "results"
    eb = evidence_boundary(root)
    legacy, legacy_excluded = spots(results)
    market_evidence_error = None
    try:
        exact, excl = collect(root, results, eb.get("elected_scored_locks", []), HOLDOUT_FIRST_WEEK, break_even)
    except (OSError, TypeError, ValueError, KeyError) as exc:
        exact, excl = [], {}
        market_evidence_error = f"{type(exc).__name__}: {exc}"
    mt = market_table(exact)
    strict_market_names = {r["market"] for r in mt}
    # Listed legacy markets with no strict observations should show unknown
    # metrics, not disappear from the readiness report.
    for m in sorted({s["market"] for s in legacy} - strict_market_names):
        mt.append({**market_table([])[0], "market": m})
    mt.sort(key=lambda r: r["market"])
    pl = pillars(root, mt, eb)
    c56 = nfl56_criteria(root)
    gate49 = all(p["pass"] for p in pl)
    gate56 = all(c["pass"] for c in c56)
    flags = _flags(root)
    return {"schema": "readiness-report/1", "evaluated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "report_only": True, "projection_ready_flag": flags.get("projection_ready"),
            "projection_ready_may_flip": gate49 and gate56,
            "nfl49_pass": gate49, "nfl56_pass": gate56, "nfl49_pillars": pl, "nfl56_criteria": c56,
            "market_rule": RULE, "pilot_rule": PILOT_RULE,
            "market_tiers": {t: [m["market"] for m in mt if m["market"] != "ALL" and m.get("tier") == t]
                             for t in TIERS},
            "holdout_first_week": HOLDOUT_FIRST_WEEK, "spots_excluded": excl, "markets": mt,
            "market_evidence": {"binding": "ELECTED_SCORED_PREKICKOFF_LOCK_APPROVED_BOOK_QUOTE_STRICTLY_PREKICKOFF_AND_FINAL",
                                "approved_books": ["FanDuel", "DraftKings", "Pinnacle", "BetMGM"],
                                "bootstrap": "WHOLE_GAME_SPOT_WEIGHTED", "error": market_evidence_error,
                                "legacy_unjoined_spots_research_only": len(legacy),
                                "legacy_unjoined_excluded": legacy_excluded},
            "evidence_boundary": eb}


def render(r: dict) -> str:
    yn = lambda b: "PASS" if b else "FAIL"
    market_evidence = r.get("market_evidence") or {}
    L = ["# Readiness report (report only)", "",
         f"Evaluated {r['evaluated_utc']} UTC by `python -m evaluation.readiness`. projection_ready on main: "
         f"**{r['projection_ready_flag']}**. May flip: **{r['projection_ready_may_flip']}**. Nothing here changes a flag.", ""]
    eb = r.get("evidence_boundary") or {}
    if eb:
        rem = eb.get("w12_remaining_eligible") or []
        post = eb.get("w12_remaining_post_kickoff") or []
        ceil = eb.get("coverage_ceiling_if_remaining_w12_lock")
        n = eb.get("pristine_games_scored")
        L += ["## Evidence boundary (derived live)", "",
              f"- Stamp: `{r['evaluated_utc']}` UTC. Counts only committed files on this tree (`derived_live={eb.get('derived_live')}`).",
              f"- Pristine holdout cited: **{n}** scored games, weeks "
              f"**{eb.get('pristine_weeks_scored')}** (revalidated from current LOCK/SCORE artifacts).",
              f"- Snapshot LOCKs on tree: **{len(eb.get('snapshot_lock_game_ids') or [])}** game ids, weeks "
              f"**{eb.get('snapshot_lock_weeks')}**.",
              f"- Week 12 packets: **{eb.get('w12_packet_count')}**; with LOCK: **{len(eb.get('w12_with_lock') or [])}**; "
              f"scored: **{len(eb.get('w12_scored') or [])}**; pre-kickoff without LOCK: **{len(rem)}**; "
              f"post-kickoff without LOCK (not retroactive): **{len(post)}**.",
              f"- Open drafts / price freezes do **not** count (`price_freeze_dir_count={eb.get('price_freeze_dir_count')}`).",
              f"- Ceiling if all remaining pre-kickoff W12 packets lock+score: "
              f"**{n}+{len(rem)}={ceil}** (shortfall vs min games at ceiling: "
              f"**{eb.get('shortfall_vs_min_games_at_ceiling')}**; min_coverage={eb.get('min_coverage')}).",
              f"- Pristine requires: `{eb.get('pristine_requires')}`.",
              f"- {eb.get('note')}", ""]
    L += [f"## NFL-49: {yn(r['nfl49_pass'])}", "", "| Pillar | Result | Evidence / blockers |", "| --- | --- | --- |"]
    for p in r["nfl49_pillars"]:
        L.append(f"| {p['pillar']} | {yn(p['pass'])} | {'; '.join(p['blockers'] or p['evidence']).replace('|', '/')} |")
    L += ["", f"## NFL-56: {yn(r['nfl56_pass'])}", "", "| Criterion | Result | Evidence | Note |", "| --- | --- | --- | --- |"]
    for c in r["nfl56_criteria"]:
        L.append(f"| {c['criterion']} | {yn(c['pass'])} | {c['evidence']} | {c['note']} |")
    L += ["", "## Market readiness", "",
          "- **Full live** (Rico's rule, unchanged): 30+ real-price graded spots on unseen games, >= +3 pts over "
          "break-even, game-clustered 95% CI > 0, >= 4 weeks.",
          "- **Pilot** (capped small-stake tier below full live sizing, added 2026-12-21): 30+ real-price graded "
          "spots on unseen games, >= +2 pts over break-even, game-clustered 90% CI > 0, >= 3 weeks.",
          "- **Fail**: clears neither tier. Pilot never flips NFL-49 P3 or projection_ready; only full live counts there.",
          "- Evidence binding: elected, scored pre-kickoff LOCK; approved books only (FanDuel, DraftKings, Pinnacle, "
          "BetMGM); quote verified pulled strictly before kickoff (a pull after the LOCK second is allowed); "
          "selection and price reproduced from the LOCK packet or the immutable pre-kickoff packet the grading row "
          "cites; result reproduced from the saved official ESPN final.", "",
          f"Unseen = week >= {r['holdout_first_week']}. Exact evidence exclusions: {r['spots_excluded']}.",
          f"Loose price grading rows (research only, no gate credit): {market_evidence.get('legacy_unjoined_spots_research_only', 'unknown')}. "
          f"Exact evidence error: {market_evidence.get('error')}.", "",
          "| Market | Spots | Games | Hit | Mean BE | Edge (pts) | Game-clustered 90% CI (pts) | "
          "Game-clustered 95% CI (pts) | Weeks | Tier | Live |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    tier_label = {"full_live": "FULL LIVE", "pilot": "PILOT", "fail": "FAIL"}
    for m in r["markets"]:
        L.append(f"| {m['market']} | {m['spots']} | {m['independent_games']} | {m['hit_rate'] if m['hit_rate'] is not None else 'unknown'} | "
                 f"{m['mean_break_even'] if m['mean_break_even'] is not None else 'unknown'} | "
                 f"{m['edge_points'] if m['edge_points'] is not None else 'unknown'} | {m.get('ci90_points') or 'unknown'} | "
                 f"{m['ci95_points'] or 'unknown'} | "
                 f"{','.join(map(str, m['weeks'])) or '-'} | {tier_label.get(m.get('tier'), 'FAIL')} | "
                 f"{'YES' if m['live'] else 'no'} |")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    r = evaluate()
    print(render(r))
    if a.write:
        (ROOT / "evaluation" / "READINESS_REPORT.json").write_text(json.dumps(r, indent=1) + "\n")
        (ROOT / "evaluation" / "READINESS_REPORT.md").write_text(render(r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
