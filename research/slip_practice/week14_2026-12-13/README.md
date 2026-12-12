# Week 14 practice price snapshot

This is a timestamped, research-only price snapshot for the 13 Sunday, December 13, 2026 games. The official NFL schedule lists the Sunday slate separately from Pittsburgh at Jacksonville on Monday, December 14.

## What is included

- DraftKings, FanDuel and BetMGM game spread, total and moneyline quotes from the public Action Network scoreboard capture at `2026-12-12T03:06:23Z`.
- DraftKings, FanDuel and BetMGM player prop quotes returned by StartWho for receiving yards, receptions and rushing yards, captured at `2026-12-12T03:06:20Z`.
- Pinnacle full-game spread, total and moneyline quotes displayed on DFStud's public line-shop page, captured during this run at `2026-12-12T03:11:18Z`.

The book update time for each quote is **unknown**. Retrieval time is not represented as provider update time. The Pinnacle guest feed in the repository collector failed with a DNS resolution error; the Pinnacle game-market entries therefore come from the named third-party line-shop display, not a direct Pinnacle API response. No Pinnacle player props were verified.

## Gaps

- No verified Pinnacle player props.
- The StartWho response exposed no passing-yard or combined rushing-plus-receiving-yard markets in this capture.
- The saved player prop feed contains main lines only; alternate ladders are not verified here.
- Player identity is the source display name. No GSIS ID mapping was asserted.
- StartWho's original raw response body was not retained, so its source-body checksum is unavailable. A canonical checksum of the preserved normalized rows is supplied in `prices.json`.
- Quotes can move. Refresh before any later practice run; expire these inputs after six hours. They are not live or closing lines.

Action Network response bodies were preserved locally during collection but are not copied into this curated research package. Their SHA-256 digests are listed in the compressed JSON price snapshot for traceability. Load `prices.json.gz` with Python's `gzip` and `json` modules; the uncompressed JSON snapshot is schema version `ghost6-price-snapshot/1.0`.

## Practice construction contract

`practice_spec.json` defines five empty practice slots: three five-leg game-market examples (spreads/totals only) and two eight-leg mixed-market examples (player props plus game markets). A practice builder must choose actual quote IDs from `prices.json.gz`, use the corresponding frozen model distributions, and estimate joint ticket probability from paired game draws when available. It must not multiply marginal probabilities when leg dependence is unknown. No ticket selections or recommendations are embedded here; no wager is placed.

The reference bankroll is $200 and permissible per-slot stake values are $10, $20 and $25. The five-slot ceiling at $25 each is $125, so no bankroll increase is required for this configuration. Any future increase is disabled unless separately requested.
