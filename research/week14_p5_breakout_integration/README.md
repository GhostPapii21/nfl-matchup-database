# Week 14 P0 learning mission, Phase 5: breakout integration (BNRN-28)

**Research only. Not validated. Not betting advice.** projection_ready=false. Production weights unchanged. Shared ledger (data/learning-state) not written. No game marked learning-complete. No Odds API pulls, no paid PFF.

Starting point: the 31/60 research candidate (2026 champion + defensive injury boost, dedup prop-join rows), from research/breakout_3160_program on the box (not in this repo). Selection is unchanged: walk-forward logistic P(breakout) refit on 2026 weeks < w, top 10 per week across all WR/TE/RB. The breakout definition is unchanged.

## Honesty labels
- The 2026 Weeks 9-14 results are **in-sample and descriptive**. Those weeks were used to pick the candidate, and Week 14 produced the Phase 4 lessons, so Week 14 is circular. None of these numbers is validation.
- The 2025 Weeks 9-18 results are a **mechanism check** on another season, not a validation.
- The only valid test is prospective scoring of 2026 Weeks 15-18 with a frozen config: see `shadow_challengers_wk15_18.json` (freeze hash `90bbd73d...`).
- Noise: a 60-pick hit count has a binomial SD of about 3.9 hits, so every delta below (from -3 to +1) sits inside noise.

## A. Mechanism checks on weeks that did not form the lesson (descriptive)
| Lesson feature | 2026 Wk4-13 Spearman with breakout (top-bottom quintile rate) | 2025 Wk4-18 | Read |
|---|---|---|---|
| H2 WR deep share x opponent explosive passes allowed (V6) | 0.049 (+3.9 pp), n=1014 WR rows | 0.000 (0.0 pp), n=1625 | Weak in 2026 and absent in 2025. Correlation with yards above own L7 average: 0.021 / 0.004 |
| H4 RB x opponent pass-D minus run-D EPA allowed (V5) | 0.044 (+2.0 pp) | 0.051 (+4.4 pp) | **Opposite to the lesson's direction.** RB breakouts rise against defenses that are weaker against the pass than the run |
| H4 RB trailing script, 0.5 - wp_pre (V5) | -0.088 (-5.8 pp) | -0.092 (-6.4 pp) | Supports V5. The candidate already carries wp_pre |
| H7 QB change x WR1 deep share | 0.026, n=50 nonzero rows | 0.065, n=76 | Too few rows to tell |
| Coverage shell compatibility (man/zone, 1-high/2-high), WR/TE | -0.018 (2026 Wk9-13 only; no team snapshot before Wk9) | not testable | Correlation with yards above own L7: WR 0.019, TE 0.122 |

## B. Top-10 walk-forward, same count and breakout definition (2026 = IN-SAMPLE)
| Config | 2026 Wk9-14 (weekly) | Δ | Wk9-13 Δ | Wk14 (formation) | 2025 Wk9-18 | Δ |
|---|---|---|---|---|---|---|
| Candidate (dedup) | 31 (4,6,5,8,2,6) | - | - | 6 | 29 | - |
| + H2 deep x explosive | 32 (4,6,5,8,3,6) | +1 | +1 | 6 | 30 | +1 |
| + H4 split + trail | 29 (4,6,4,8,2,5) | -2 | -1 | 5 | 32 | +3 |
| + H7 QB change x WR1 deep | 28 (4,5,5,7,2,5) | -3 | -2 | 5 | 28 | -1 |
| + coverage shell compat | 30 (4,6,4,8,2,6) | -1 | -1 | 6 | n/a | - |
| + all lessons (H2,H4,H7) | 30 (4,6,5,8,2,5) | -1 | 0 | 5 | 31 | +2 |
| Rule V5: skip RB with wp_pre<0.40 (a priori) | 31 (4,6,5,7,3,6) | 0 | 0 | 6 | 32 | +3 |

Stage 2 results (same data) still stand for the other areas Rico named: WR opportunity allocation (snap proxy) -5/-2, QB-specific targeting 0/-1, position zone compatibility -1/-1, RB efficiency -4/+2, TE features -2/0, false-positive script/volatility -2/+3, route/alignment lane PROXY -3/0. Each pair is the 2026 in-sample delta, then the 2025 delta.

## C. False-positive flags on the 60 selections (in-sample, descriptive; nobody dropped)
- All 60: 31 hits.
- V5 trailing-script RB (wp_pre < 0.40): 7 picks, 2 hits (Warren W10, Pollard W11, Hubbard W12 hit, Robinson W13, Hubbard W13, Robinson W14, Pollard W14 hit).
- Negative coverage-shell compatibility (< -0.10): 10 picks, 3 hits.
- Positive coverage-shell compatibility (> 0.10): 4 picks, 1 hit.
- QB change: 8 picks, 4 hits (no false-positive signal).
- H2 deep vs explosive defense (WR deep share ≥0.20, opp explosive ≥1.15x league): 2 picks, 0 hits (JSN W13, D. Smith W14).
- These counts are tiny (n=2-10) and in-sample. The 2026 V5 skip swapped 7 picks with 2 hits for 7 with 2 hits.

## What could not be tested and why
- Verified coverage assignments, route trees in 2026, and pre-snap receiver alignment: Phase 3 film determined 0 of 292 coverage assignments, there is no free 2026 route-participation or alignment feed, FTN has no receiver alignment, and PFF was not used.
- The shell-compat test uses one public source (the Sharp team table) plus 2023-25 player splits. Per the standing rule, Sharp coverage needs a second source, so it is a caution flag.
- H1 (QB-status interval widening), H3 (sacks), H5 (total tails) and H6 (TNF, n=1) are not features for a top-10 breakout ranking.

## Files
- `scripts/phase5_eval.py` builds all the outputs. It reads /tmp/b3160 d26x/d25x parquet (stage2 build) and pbp via /tmp/pr316 engines.
- `scripts/lab_stage2_copy.py` is a verbatim copy of the stage2 lab.py it imports.
- `topk_eval_descriptive.csv`, `mechanism_checks.json`
- `board_all60_with_lesson_flags.csv`: all 60 candidate picks with flags, and whether each challenger kept them.
- `challenger_swap_ins_visible.csv`: 30 swap-in rows that challengers would add. They are shown and not added to the primary.
- `shadow_challengers_wk15_18.json`: the frozen S1/S2/S3 specs, the Stage 2 (a)-(e) carry-overs, the scoring protocol and the hashes.
