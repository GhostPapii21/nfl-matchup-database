# Additive Breakout Radar
The radar flags research opportunities only. It does not replace, sort, or rewrite the Legacy MC projections or set `projection_ready`. The earlier per-trial receiver/non-target export remains available, and neither the old global synthetic suppression nor a league-wide shell is used here.

## Per-game use
1. Build an authoritative pregame packet and the same-game breakout board with its verified two-team personnel census. Keep its SHA-256 and personnel fingerprint. Use a same-game original Legacy MC residual/unconditional artifact, not the experimental target-budget or synthetic role stress candidate.
2. Generate the free PBP evidence from a pinned, dated PBP capture and same-source position IDs. Use a source manifest with `pbp` and `positions` entries, each with local relative `path`, `sha256`, `available_utc`, and original HTTPS `source_url`. The manifest directory must contain its sources; the producer writes only a new output file.

   ```sh
   python -m dashboard.breakout_radar_sources --game GAME_ID --as-of ISO_WITH_OFFSET \
     --sources sources.json --sources-sha256 SHA256 --out new-pbp-evidence.json
   ```

3. Construct the separately pinned input manifest. It points to small local JSON receipts with `path`, `sha256`, and first-known `available_utc`; it must use the same cutoff, game, packet and personnel identity. Pin sizes and path containment are checked before rendering.
   - `schema: "nfl-breakout-radar-input/1"`
   - `game_id`, `as_of_utc`, `packet_sha256`, `personnel_fingerprint`
   - `legacy`: the original, hashed Legacy MC residual/unconditional artifact.
   - `evidence`: output from step 2, or a normalized receipt from independently verified pregame sources. Retain actual route run and dropback counts as `route_basis: "observed_receiver_routes_per_dropback"`. A documented on-field 11/12/13 personnel signal is separately `personnel_basis: "observed_on_field_charted_11_12_13"`. A target location, inferred slot, bare snap, or team usage rate is **not** either of those inputs.
   - Optional `market`: observed DraftKings same-game full-game receiving-yards capture, in a normalized receipt with both prices and a stable player ID for every quoted line. It includes `game_id`, `book:"draftkings"`, `market:"player_reception_yds"`, `period:"FULL_GAME"`, `observed_utc`, and `quotes` entries of `player_id,line,over,under`. Set `complete_player_market:true` only when the source proves the full player market at that capture; otherwise missing matches stay unknown.

4. Produce a separate briefing after verified personnel and before authoritative NFL kickoff. The renderer cannot use a post-kickoff replay as a live flag.

   ```sh
   python -m dashboard.brief --game GAME_ID --offline \
     --breakout-board VERIFIED_BOARD.json --breakout-board-sha256 BOARD_SHA256 \
     --radar-bundle RADAR_INPUT.json --radar-bundle-sha256 BUNDLE_SHA256 --radar-out /new/dir
   ```

   The optional standalone `python -m dashboard.breakout_radar` produces the same additive table with no picks. A missing exact Legacy 60+ tail remains unknown; it is not interpolated from fixed 80+/100+ entries in the live view. The sealed historical q101 study has separate reconstruction assumptions.

## Rules and validation limits
- Depth takes precedence at strictly below 3.5 prior or unchanged projected targets, or for a verified no-line player. A higher-volume matched DK player is primary. Missing/stale quote coverage without low-volume evidence stays unclassified.
- The WR1/TE1 reference roles are assigned from prior team games, independently of target-day results. A defense must allow a smaller target share than the league and rank in the top quarter for suppression, with enough teams/games observed. Short/middle/deep and left/middle/right are recorded target geography, not coverage assignments. Hit-or-sack is an observable pressure **proxy**, not measured pressure.
- Suppression alone does not mark a player eligible to receive a reallocation. The rule requires a verified available secondary player and active observed route or personnel participation. The separately callable `preview_reallocation` is a same-trial, budget-conserving research sensitivity given an explicit rate, not a calibrated effect or production override. Without the participation evidence it cannot transfer targets.
- Route velocity and verified yards-per-target can flag a depth player without implying matchup causality. Efficiency requires at least 8 prior targets; low-volume conversion alone was not strong enough to displace Legacy ranking. No push alert or automatic production promotion.
