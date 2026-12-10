# NFL sportsbook market snapshots

This directory stores immutable, timestamped sportsbook observations for matchup research. Each pull is a separate JSON file named `YYYY-MM-DD_AWAY_HOME_pregame_HHMMET.json`; do not overwrite earlier captures.

Each snapshot records the actual provider quote/capture time separately from retrieval time, bookmaker, event identity, market, line, both prices when available, and source URL. Missing markets and unsupported books remain explicitly unavailable. Do not interpolate alt prices or infer offers from a main line. Store only thresholds actually displayed by a sportsbook; an alt ladder is not a substitute for the exact requested threshold.

For a refreshed board after official inactives, create a new file and compare it against the prior snapshot. Verify participants and book coverage at that time. A third-party comparison page is a sourced observation, not an authenticated sportsbook API feed. Do not treat retrieval time as quote time if the source does not disclose a quote timestamp.

Current initial capture: [MIN at NE, Dec. 10, 2026, pre-inactives](2026-12-10_MIN_NE_pregame_1254ET.json). It contains main player prices from DraftKings, FanDuel and BetMGM, plus game lines from those books and Pinnacle. Requested exact alternate thresholds were not fully available in the captured sources.
