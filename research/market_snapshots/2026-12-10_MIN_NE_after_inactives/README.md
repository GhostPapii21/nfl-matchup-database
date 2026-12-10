# MIN–NE: official-inactives rerun, December 10, 2026

**Research only.** Executed 6:52:31–6:53:30 p.m. ET, before 8:15 p.m. kickoff. No forecast was marked production-ready or substituted for a production freeze.

The [Vikings](https://www.vikings.com/news/inactives-patriots-week-14-2026) and [Patriots](https://www.patriots.com/news/week-14-inactives-vikings-at-patriots) published official lists at 6:45 p.m. ET. The Patriots' list covers both clubs. The parent research run already had Cousins and DeVito starting and excluded Maye and Myles Price. The after-run validates the exact GSIS IDs for both lists against the original roster, checks all five offensive inactive IDs are excluded from native participation, and records original board, patched board, prior play-by-play, memory and roster hashes in the bundle. Kyle Williams drops out of the modeled pool; Reggie Gilliam enters. The model only refreshes modeled offensive availability; it does not re-estimate an independent Blake Cashman or offensive-line effect. Not being listed as inactive does not imply a player has a model distribution.

| Method | Favorite controls | Competitive | Underdog chases | Residual (separate) |
|---|---:|---:|---:|---:|
| Monte Carlo | 100,000 | 100,000 | 100,000 | 100,000 |
| Game Randomness | 100,000 | 100,000 | 100,000 | 100,000 |
| Calibrated Bias | refused | refused | refused | refused |

Native score checks passed for both completed methods. All counts are accepted trials, not attempts; MC attempted 920,000, GR 1,300,000. GR still generates fractional receptions and is not used for the market-probability comparison. Bias was refused for invalid calibration provenance, including engine/feature mismatch and no qualifying chronological holdout. The methods disagree: unconditional mean points, MIN 21.82–NE 17.32 for MC, MIN 21.27–NE 26.82 for GR. These are separate research estimates, not combined. Both research runs used the same native code, seed policy, source bytes and memory, but each scenario uses its own acceptance sampling; small differences should not be interpreted as precise injury effects.

- `projection_comparison.csv`: before/after MC means and quantiles for the five player-prop categories when the model produces the stat. Combined yards is the native same-trial sum.
- `quote_comparison.csv`: over/under/push probabilities evaluated at the original lines, then at separately observed after-inactive lines. Newly observed does not mean publisher-timestamped. Missing books, markets and player distributions are not imputed. Multiple candidate main lines are not forced into one-to-one price comparisons.
- `bundle.zip`: exact integer/half-yard threshold support, native records with team, usage and touchdown distributions, machine receipts, roster census, models versus prices, isolated board and official source attestations.

The 6:54 p.m. ET price refresh found **250 player-prop quote rows**, with **238** matching a modeled player and market. Pinnacle (62 rows) was retrieved from its public feed; DraftKings (64), FanDuel (62), and BetMGM (62) were displayed by StartWho, not directly verified at those books. No source exposed individual quote timestamps. No refreshed combined-yards price was observed, so the file keeps available older FanDuel combined lines separate; only Pinnacle yielded fresh QB passing lines. The Edge Labs page was rechecked and still displayed its 12:54 p.m. ET capture, so none of those quotes were relabeled as new.

Production remains blocked: 6/9 requested cells executed, zero Bias trials, GR count defect, no qualifying exact-price market calibration, no independent paired baseline-versus-learning proof or certified hosted continuity. Current main review `f1006058`: the 22:40Z packet is labeled research-only, no matching Actions acceptance receipt, latest Render daily run 133 passed / 6 failed (exit 2). No merge, deployment, or production forecast lock.
