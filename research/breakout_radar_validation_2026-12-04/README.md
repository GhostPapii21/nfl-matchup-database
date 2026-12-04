# Legacy MC breakout radar historical evaluation

**Research only.** Legacy probabilities were never modified. The additive radar was used only as a boolean flag; no conditional transfers passed strict evidence and no thresholds were tuned against outcome labels. This replay did not ingest frozen 2026 Weeks 13–16, update them, publish a probability model, or change `projection_ready=false`.

## Cohort and evidence

- 400 scored games: 2024 W10–18, 134 games / 2,806 player-games; 2025 W10–18, 137 / 2,839; 2026 W4–12, 129 / 2,246. The existing q101 files and all three backing walk-forward originals match the historical archive manifest. Cohort enrollment used only offensive snaps or tagged targets from the preceding five same-season team games, all strictly before the game date. Current-game appearances are used only to settle the already-enrolled candidates; the Legacy archive itself contains active-only rows, so its player list is not used to enroll candidates. Seven 60+, three 80+, and one 100+ yard outcomes fall outside the enrolled cohort and are reported separately.
- 7,891 settled player-games: 4,928 weekly-stats + PBP, 2,234 official gamebook + PBP, 729 independently confirmed offensive-snap appearances and zero in PBP. NFL gamebook PDFs and final scores verified for all 129 scored 2026 games. 26 receiving-yard conflicts and 28 missing second-source rows are excluded. The 2026 archived weekly feed is incomplete, so prior-game efficiency is earned only from paired weekly/PBP agreeing rows; the 3,750 omitted prior active opportunities include absent summaries as well as discrepancies. That is a coverage limitation, not evidence of poor player efficiency.
- Market status: 839 verified active pregame DraftKings receiving-yard lines; 0 provably absent lines; 7,052 unknown. Raw provider file SHA, game/event/team identity, capture and source update clocks, and both sides are verified. Quote archive did not substantiate 2024–25 receiving-yard prices. Missing capture alone is not an unlisted player.
- Cohorts: 5,194 depth (3,266 Legacy yard-grid supported), 383 DraftKings-priced primary (364 Legacy supported), and 2,314 unclassified. Depth takes precedence if either the prior verified active-game target mean (at least two same-team known active prior games, no DNP zeros) or separately the Legacy mean integrated from its q101 target grid is below 3.5, or if a line is proven absent. No verified absence was admitted. 2,493 qualified both ways, 2,005 by prior mean only, and 696 by Legacy mean only. No unmodeled player is assigned a Legacy yard probability.
- Legacy threshold probabilities are 1%-grid empirical reconstructions. Log loss clips these approximations to .005–.995. The historical archive uses a week-based cutoff and schedule team-implied values; it is not an independently timestamped replica of the exact market state before each historic game. That caveat precludes a production calibration claim. Full route-run participation, date-qualified formation membership, defensive assignment, and bracket evidence were unavailable under the strict policy, so only the efficiency trigger actually fired.

## Outcome

| Depth tail | Hits | Legacy log loss | Radar correct / flags | Radar precision | Radar recall | Paired Legacy vs radar hits, equal 523 alerts |
|---|---:|---:|---:|---:|---:|---:|
| 60+ | 183 | .18935 | 40 / 574 | 6.97% | 21.86% | 69 vs 38 |
| 80+ | 69 | .09029 | 16 / 574 | 2.79% | 23.19% | 21 vs 15 |
| 100+ | 19 | .03390 | 5 / 574 | 0.87% | 26.32% | 6 vs 5 |

Equal-alert comparison is restricted to the 3,266 depth player-games with both a Legacy receiving-yards forecast and a radar decision. Radar flagged 523 of them; Legacy ranks the same 3,266 and receives the same 523-alert budget. Separately, the 51 radar flags among 1,928 unmodeled depth players found two 60+, one 80+, and zero 100+ hits. At a fixed Legacy 20% threshold, radar surfaced 16 depth 80+ and five 100+ hits that Legacy did not flag, but it lost all three matched-budget comparisons. Do not promote radar to default alert or probability adjustment. Primary Legacy log loss was .47044 at 80+ and .27138 at 100+, on 364 Legacy-priced priors, not all 383 primary rows.

The compressed receipt `RADAR_DK_FINAL.json.gz` (SHA-256 `dec91afe5f726a19413dcc8edd656f9d9b0ef01ab7be54c8a32041583d2b1d63`) includes per-season cohorts, alert baselines, Brier, bin reliability, source SHA evidence and all settled rows.

```sh
PYTHONPATH=. python research/breakout_radar_validation_2026-12-04/evaluate.py | gzip -n -9 > /path/to/new/radar.json.gz
```

[Machine-readable cohort and threshold summary](RADAR_DK_SUMMARY.json) · [Opt-in pregame runbook](RUNBOOK.md).
