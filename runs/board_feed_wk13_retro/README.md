# Week 13 retro engine run (SF-NYG, PHI-ARI, BUF-NE)

These three games had no engine feed before kickoff (QB unresolved: Purdy/Mac Jones, Beck/Slovis, NE starter), so the
same-night game review had no learned reads to grade. Run on 2026-12-06 after the 1 PM games, from pre-game inputs only:

    python -m engines.board_feed run --games 2026_13_SF_NYG 2026_13_PHI_ARI 2026_13_BUF_NE --cutoff 2026-12-06 \
        --n 100000 --work runs/board_feed_wk13_retro --out runs/board_feed_wk13_retro/feed --skip-dooe
    POSTGAME_ASOF=2026-12-06 python -m postgame_review.live --week 13 --retro --feed-dir runs/board_feed_wk13_retro/feed \
        --games 2026_13_SF_NYG 2026_13_PHI_ARI 2026_13_BUF_NE --out runs/board_feed_wk13_retro/reads

sim_v7 cutoff 2026-12-06 (no play from that day); POSTGAME_ASOF hides every 12-06 game from the learning loop's history;
lines are the FanDuel prices saved before kickoff (pregame/direct_lines). QBs the engine used: Purdy / McCarthy,
Milton / Slovis, Allen / DeVito. DOOE skipped (not used by the reads). sim_v7 and spatial raw outputs are not
committed (16 MB); the feed keeps every quantile the reads use. Labeled retro in every review; never posted as a read.
