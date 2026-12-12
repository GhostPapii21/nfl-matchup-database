# Sunday full-game breakdown — trigger spec (shadow only, refs NFL-107)

Entry point: tools/sunday_full_breakdown.py (repo branch research/sunday-breakdown-20261211).
Status of every output: SHADOW_RESEARCH_ONLY_NOT_PROJECTION_READY_NOT_BETTING_ADVICE. No picks, no bets.

## What it does
1. Slate = dashboard/data/2026_*.json boards whose game.date equals --date.
2. Layer inventory (LIVE / STALE / UNKNOWN; never zero): nflverse pbp, sim pbp pin, Sharp coverage,
   NGS, PFR, nflverse + ESPN injuries, snaps, FTN, NFL gamebooks, film index/mechanisms, defense allowed
   by position, coverage defenders, head to head, weather (flag only), recent production, spread/total,
   free book prop lines, lesson tables.
3. Lessons, walk-forward (evidence strictly before the slate date), two lanes:
   - projection: learning/lessons_loader.py (research/learning-loop-fix-20261211) when present, else
     read-only fallback rcv-layer/closed_loop (LESSON_REGISTRY, lesson_weekly_v3_1, structured_lessons_by_week,
     film_mechanisms). Numeric overlay only for player/defense lessons whose group is QUALIFIED at the latest
     ord <= target ord, capped at the frozen prereg cap (30%, TDs 8%). Store lessons are reported (fired / flags).
   - slip_construction: generator_rules.json (SGP study) + slip lessons. Only shapes the slip guardrail
     section; never touches projections.
4. Baseline = sim_v7 UNCHANGED (python -m engines.sim_v7.cli run --game G --n N --cutoff DATE), or an archived
   sim_v7 run with --baseline archive --baseline-dir DIR.
5. Per game: expected script (sim scenario mix + quarter for/against), edge sources, coverage and target-able
   defenders, limited players (RB carry share < 50% = don't play), injury/role risks, weather flag, H2H, film
   context, player table (mc/bias/gr medians, reference, overlay, lessons, book line, sources + pull times),
   pre-mortem.

## Scheduled trigger (Rico creates the routine; this file only documents it)
Run from the repo worktree, after boards are refreshed by the existing board build (dashboard/build.py,
not run by this tool):

    cd /workspace/wt-sunday-breakdown-20261211 && \
    python3 tools/sunday_full_breakdown.py --date "$(date +%F)" --n 100000 \
      > /workspace/nfl-runs/$(date +%F)-SUNDAY.log 2>&1

- Timing: Sunday 11:40 AM ET (after the ~11:30 AM ET inactives for 1:00 PM games). Optional refresh 3:15 PM ET
  for 4:05/4:25 games (same command; the sim refuses any game whose kickoff has passed, which shows as rc=1
  "FAILED" for that game and baseline "unknown" in the report).
- Expected runtime: about 40 s per game at n=100,000 (archived Dec 6 run meta runtime_seconds 39.97 for
  DET@ATL) -> roughly 9-12 minutes for a 13-game slate; the breakdown itself takes ~2 s.
- Outputs: /workspace/nfl-runs/<date>-SUNDAY/{breakdown.md, breakdown.json, layers.json, sim_v7/*.sim_v7.json}
  plus a copy of the three report files in runs/sunday_breakdown/<date>/ in the worktree (not committed or
  pushed automatically).
- Exit code: 0 when every game has a baseline; 3 when at least one game has no sim output (report still written).
- Readiness only: python3 tools/sunday_full_breakdown.py --date 2026-12-13 --readiness

## Known limits
- sim_v7 data.py pins 2026 pbp to weeks 1-12 (pbp_2026_w1_12_pulled_20261201T1507Z). Week 13 pbp is on disk but
  not in the sim; moving the pin is a model-input change and needs Rico's OK.
- As of ord 202613 no player-level lesson (player_bias, ev_air, defense_bias) is QUALIFIED, so the numeric overlay
  equals the baseline. The QUALIFIED group lessons (market_gap, spread_cal, inj_report, weather) need the
  shadow_applier learner fit per player and are reported, not applied. Weather is a flag regardless.
- The Dec 6 dashboard boards were regenerated after kickoff, so the sim gate correctly refuses a pregame re-run;
  the dry run uses the archived sim_v7 outputs (runs/board_feed_2026-12-06/sim_v7, 9 of 12 games) and flags the
  board timing in each game's pre-mortem.
