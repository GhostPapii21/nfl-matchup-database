# Film learning governance (closed loop, shadow only) — refs NFL-98 / NFL-99 / NFL-100
Adopted Dec 10, 2026 (ET) at Rico's request (Dec 9). Machine-readable version: `FILM_LEARNING_GOVERNANCE.json`. Enforced by `film_mechanisms/tools/governance_check.py`, which `weekly_loop.py` runs every cycle (rc=7 on failure).

## What every learning cycle must produce
For **each** of the 10 topics below: one league-level lesson **and** one lesson for **each of the 32 teams**, or an explicit `insufficient_evidence` record that says why and what data is needed.

| id | topic |
|---|---|
| a_breakout | Breakout games: what causes them, which player types have them (joined with the loop's existing breakout profiles) |
| b_rb_production | RB production per team: what each RB does, how he is limited, how opponents limit him |
| c_strengths_weaknesses | Strengths and weaknesses of every team |
| d_defense_scheme | Defensive schemes and mechanisms, incl. third-down conversion rates |
| e_qb_mechanisms | QB roles, changes and mechanisms |
| f_receiving_te | Receiving and tight-end mechanisms |
| g_coverage_vs_team_type | Which coverages work vs which team types |
| h_te_susceptibility | Why some defenses are TE-susceptible and others are not |
| i_wr_100_yards | Why some WRs get 100-200 yards and others do not |
| j_team_quality | Team-quality differentiators (must include DAL vs LA) |

## Lesson rules
- Fields: lesson_id, topic, scope, mechanism (a causal statement, not just a stat), evidence (source + pull time; film items: game_id, asset, timestamp, observation), sample_size, status, applies_to_sims=false, walk_forward spec.
- Status is `shadow_quarantined` or `insufficient_evidence`. Nothing reaches sim draws until a pre-registered walk-forward test (wk14+, forward only) passes **and** Rico approves in APPROVALS.json.
- No invented numbers. Missing data is "unknown", never zero.
- A coverage-shell claim needs a film observation (game + timestamp) or a labeled source. Otherwise the shell is "unknown".
- Film is post-game evidence. It never feeds a pregame projection for the same game.
- Per-game mechanism files must say whether the game was film-analyzed or data-only.

## Fail conditions (cycle stops with rc=7)
Missing topic; a team missing for any topic; DAL vs LA comparison missing; a lesson without source/pull time or sample size; any lesson with applies_to_sims=true; a film game in the window with no per-game record.

## Not allowed
No change to sim_v7, weights, formulas, calibration, projection_ready, protected flags or evaluation protocol files. No PFF login or stored credentials. No YouTube scraping where data exists. No paid Odds API pulls.
