# Descriptive 2025 personnel and target-depth proxy

Run from the repository root with the repository Python dependencies (pandas, pyarrow):

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python - <<'PY'
import json
from engines.breakout_proxies import historical_alignment_plans
players = {"KC": ["00-0030506", "00-0039067", "00-0038997", "00-0038134"]}
print(json.dumps(historical_alignment_plans(".", players, "2026-12-04T01:15:00Z"),
                 indent=2, sort_keys=True))
PY
```

This reproduces `ALIGNMENT_RECEIPT.json`. The four GSIS IDs identify Travis Kelce, Rashee Rice, Josh Downs and Kenneth Walker III in the historical roster; KC is only the requested research display grouping, not proof of current eligibility. The cutoff is a research calendar boundary (exclusive Eastern NFL game day), not a claim this receipt existed pregame. Includes only 2025 regular-season targeted passes, joining exact game/play IDs. Other packages are not recoded to 11/12/13. The fixed 0 to <8.5 yard aDOT band is underneath; an RB there can receive an outlet **proxy**, not charted timing, checkdown read order, or formation alignment. At least five matched targets are needed per package. No forecast adjustment is executed.

| Immutable input | SHA-256 | Acquisition evidence |
|---|---|---|
| `fixtures/week8/phase_walk/src/pbp25.parquet` | `c6ecedd6d678cc37ed316b23ef84ee1ec6abb69c514bb11868a7ebd5a367df29` | Fixture bytes verified; upstream acquisition unknown per historical tail manifest. |
| `data/historical/nflverse/charting/participation_2025.parquet` | `3b26b9487267f011fdbafbce133800ce964c963fdb8b27725abf65663cc46e0f` | Existing companion provenance records NFLverse download at `2026-12-02T10:47:00Z`; no earlier date inferred. |
| `data/historical/nflverse/ros_2025.parquet` | `902904a0500f066f02ef23f7857e3db35060517e50ffcfe36cc1bc5c6d230f70` | Roster bytes verified; original acquisition timestamp not attested. |

The joined snapshot therefore retains `available_at_utc: null` and `point_in_time_verified: false`. Historical participation lists called coverage and man/zone type but no pre-snap safety-alignment field. The [NFL's public split-safety coverage](https://www.nfl.com/stats/ngs/trends), [Sharp's middle-open coverage](https://www.sharpfootballanalysis.com/stats-nfl/nfl-coverage-schemes/amp/), and [StatRankings' Cover 2/4/6 aggregate](https://statrankings.com/nfl/advanced/teams/coverage/two-high-rate) are not substituted for a timestamped, explicitly measured pre-snap two-high shell. Target multipliers are empty.

## Unweighted role target share

`PBP_TARGET_SHARE_RECEIPT.json` uses `pbp_target_share_fallback` on 11,234 named regular-season pass targets through Nov 30, selected with `pass_attempt=1` and `play_type=pass` from the immutable Dec 1 Week 1–12 NFLverse PBP. Player positions are attached by exact (season week, offense code, GSIS ID) using the paired frozen weekly roster, preserving the denominator when a position is missing or conflicted. The receipt records both source hashes. It ranks WR1/TE1 by targets in the three *earlier* observed offense-team games, with stable GSIS tie-breaks, discards cutoff-day/later targets, and then counts each role's actual targets divided by all named team targets in the outcome game. A frozen rank surrogate not targeted is a zero for this descriptive role measure, not evidence of active/inactive status. The league comparison excludes games against that focal defense and both samples require three eligible games. This unweighted comparison is intentionally separate from the dated two-high rule and cannot apply an adjustment.

Dec 4 no-cost cross-check: [NFL Next Gen Stats methodology](https://www.nfl.com/news/next-gen-stats-new-advanced-metrics-you-need-to-know-for-the-2025-nfl-season) distinguishes pre-snap alignment from post-snap coverage. The dated [Advanced Football Stats Week 12 snapshot](https://advancedfootballstats.com/premium/coverage/2026/12) exposes only the league-wide pre-snap transition chart publicly; defense-specific charts require a subscription. The league average cannot stand in for an opponent-specific rate. No account, purchase, or restricted data was used.
