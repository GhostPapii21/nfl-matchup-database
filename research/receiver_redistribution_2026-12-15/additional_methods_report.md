# Additional native research methods

The protected Spatial and DOOE entry points both completed against the frozen SIM V7 baseline at code revision `2be1fae0759ab300d770ae066f60d87e9a4e4eb8`. Forecast cutoff was 2026-12-16 02:39:03 UTC, before kickoff. Both used source cutoff 2026-11-24 and seed 20261129. Both validated the frozen recall receipt and board hash.

- Spatial ran 100,000 games across its related neutral, opponent-only and matchup modes. Its script subsets are derived from those games.
- DOOE ran 100,000 games for each of V3_dynamic and V4_full. Script subsets are derived from those games. The variants share model structure.
- The reported Spatial and DOOE conservation and finite-output checks passed. The archives contain complete native output summaries, receipts, and auxiliary files, without individual trial arrays.
- MC/GR retained 100,000 per primary script. Spatial/DOOE do not provide 100,000 accepted trials per script. Do not count their variants as extra independent votes.
- The repeated SIM V7 baseline matched all 1,932 output rows after excluding the input hash. The hash changed between revisions. This checks reproducibility of those distributions, not predictive accuracy.

## Unconditional mean receiving yards

| Player | MC | GR | Spatial matchup | DOOE V4 |
|---|---:|---:|---:|---:|
| Mike Evans | 39.6 | 52.6 | 45.9 | 50.2 |
| Deebo Samuel | 22.6 | 13.1 | 20.6 | 22.7 |
| Keenan Allen | 27.3 | 14.3 | 31.6 | 34.9 |
| George Kittle | 44.3 | 65.7 | 40.7 | 45.3 |
| Christian McCaffrey | 25.1 | 47.2 | 27.0 | 29.9 |

These are model means, conditional on the frozen board's availability assumptions. They are not hit probabilities. The large GR differences are model disagreement worth investigating, especially for Kittle and McCaffrey. The methods share source data and some assumptions, so agreement is not independent proof of an edge.

[Detailed selected distributions, checks and hashes](additional_methods_audit.json) · [Spatial output bundle](spatial.tar.gz) · [DOOE output bundle](dooe.tar.gz)
