"""Turn held-out validation results into Ghost6 research-intake notes (quarantined, weight 0).

    python -m analytics.week_intel.lessons --validation research/week_intel_2026-12-20/validation.json \
        --out research/learning_memory/research_intake/week15_team_quarter_intel_20261220.json

The intake file is read by ``ghost6.intake.ingest_reconciled_intakes`` (listed in RECONCILED_INTAKES),
so every note is recalled pregame for the teams it names, stored append-only with a content hash
(identical evidence is never stored twice), and never used as a projection modifier. A null result
("this trend does not beat the closing line") is a verified discovery too: it tells pregame readers
which displayed trend NOT to lean on.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone

ALL_TEAMS = ["ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND", "JAX",
             "KC", "LA", "LAC", "LV", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS"]
SRC = "analytics/week_intel/validate.py"


def _lid(slug: str, evidence: dict) -> str:
    h = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()[:10]
    return f"WI-{slug}-{h}"


def _note(slug, claim, finding, caveats, evidence, cls, situations, confidence, contradictory, observed, eligibility):
    return {"id": f"wi-{slug}", "lesson_id": _lid(slug, evidence), "teams": ALL_TEAMS, "status": "research_only",
            "claim": claim, "verified_finding": finding, "caveats": caveats, "available_at": observed,
            "observed_at": observed, "evidence_class": cls, "applicable_situations": situations,
            "confidence": confidence, "held_out_result": evidence, "contradictory_evidence": contradictory,
            "source_evidence": {"script": SRC, "dev_seasons": "2018-2023", "held_seasons": "2024-2026 (through week 15 Saturday)",
                                "line_source": "nflverse reported closing lines (book/time unverified)",
                                "period_source": "official gamebooks 2026, nflverse pbp cumulative scores 2018-2025"},
            "recall_eligibility": eligibility}


def build(v: dict, observed: str) -> dict:
    notes = []
    h1 = v["H1_last5_ats_streak_next_ats"]["result"]
    notes.append(_note(
        "ats-last5-streak-null",
        "A team's last-5 ATS record does not predict its next ATS result.",
        f"Teams 4-1+ ATS covered next {h1['held']['hot_rate']} (n={h1['held']['hot_n']}) held-out vs {h1['held']['all_rate']} base; "
        f"1-4 or worse covered {h1['held']['cold_rate']} (n={h1['held']['cold_n']}). Cold-team sign flipped between dev "
        f"({h1['dev']['cold_rate']}) and held-out, so it is noise.",
        "Closing lines are nflverse reported closes. Team-game rows count each game twice (both sides).",
        h1, "confirmed_null_finding", ["any game", "ATS record shown in week intel"], "medium",
        "dev cold teams covered 54.4% (z 1.66) but held-out 44.9% (z -1.43): opposite signs.", observed,
        "recall as a caution: do not read ATS streaks as a lean"))
    h2 = v["H2_season_over_rate_next_over"]["result"]
    notes.append(_note(
        "over-rate-hot-teams-regress",
        "Teams whose games went over 60%+ of the time so far this season go over LESS than the base rate next game.",
        f"Dev: hot over-rate teams went over {h2['dev']['hot_rate']} vs base {h2['dev']['all_rate']} (z {h2['dev']['hot_z_vs_all']}, n={h2['dev']['hot_n']}). "
        f"Held-out: {h2['held']['hot_rate']} vs {h2['held']['all_rate']} (z {h2['held']['hot_z_vs_all']}, n={h2['held']['hot_n']}).",
        "Same direction in both splits but held-out is not significant at 95% (|z| < 1.96). Research hypothesis only; "
        "a mechanism (market over-adjusts totals to recent overs) is NOT confirmed.",
        h2, "research_hypothesis", ["game totals", "team over/under record shown in week intel"], "low",
        "held-out cold teams (<=40% overs) went over at the base rate (z 0.11), so the effect is one-sided.", observed,
        "recall as hypothesis; never as a lean or weight"))
    for slug, key, claim in (
            ("q2-margin-persistence-null", "H3_q2_margin_persistence",
             "Season-to-date second-quarter scoring margin does not predict the next game's Q2 margin beyond the closing spread."),
            ("h2-adjustment-persistence-null", "H4_second_half_adjustment_persistence",
             "A team's 'second-half adjustment' (2H margin minus 1H margin) does not persist to the next game."),
            ("opp-adjusted-offense-null", "H5_opp_adjusted_offense_vs_implied_total",
             "Last-5 opponent-adjusted scoring does not predict points vs the market-implied team total."),
            ("implied-total-streak-null", "H6_points_vs_implied_streak",
             "Beating the implied team total over the last 5 does not carry to the next game."),
            ("q1-scoring-persistence-null", "H7_q1_scoring_persistence",
             "Season-to-date first-quarter points do not predict next-game Q1 points beyond the implied team total.")):
        r = v[key]["result"]
        notes.append(_note(
            slug, claim,
            f"Held-out MAE {r['held_mae_base']} without vs {r['held_mae_with']} with the trend (gain {r['mae_gain']}, "
            f"95% CI {r['gain_ci95']}, n={r['n_held']}); fit on {r['n_dev']} dev rows.",
            "Linear test on team-game rows; a non-linear or matchup-specific effect is not ruled out.",
            r, "confirmed_null_finding", ["quarter/half markets", "team scoring trends in week intel"], "medium",
            None, observed, "recall as a caution: display only, no lean"))
    f1 = v["F1_first_half_vs_half_of_close"]["pooled"]
    notes.append(_note(
        "first-half-half-close-unbiased",
        "Half of the full-game closing total (rounded to 0.5) has been an unbiased first-half total reference.",
        f"{f1['games']} games 2018-2026: 1H went under it {f1['under']} times, over {f1['over']}, push {f1['push']} "
        f"(under share {f1['under_share_of_decided']}, z {f1['z_vs_50']}); median 1H total minus half-close = {f1['h1_median_minus_half_close']}.",
        "This is a derived threshold, not a book price; real 1H markets carry vig and their own shading. No 1H odds are stored.",
        f1, "confirmed_structural_fact", ["first-half totals", "derived 1H thresholds in week intel"], "medium",
        f"under beat over in {f1['seasons_under_gt_over']} of 9 seasons; 2023-24 leaned over.", observed,
        "recall as context for 1H reads"))
    return {"schema_version": "research_intake_reconciled_v1",
            "title": "Week intel held-out checks: team, ATS/OU and quarter trends vs the closing line",
            "created_at_utc": observed, "source_cutoff_utc": observed, "forecast_status": "research_only",
            "numerical_weight": 0, "notes": notes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--validation", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--observed-at", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    a = ap.parse_args(argv)
    doc = build(json.load(open(a.validation)), a.observed_at)
    json.dump(doc, open(a.out, "w"), indent=1)
    print(f"wrote {len(doc['notes'])} notes to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
