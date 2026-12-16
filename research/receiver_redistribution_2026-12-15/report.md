# SF receiver redistribution study: Week 15 at Los Angeles Chargers

**Research cutoff:** 2026-12-15 12:00 ET  
**Game:** San Francisco 49ers at Los Angeles Chargers, scheduled 2026-12-17 8:15 PM ET  
**Status:** Retrospective evidence reconciled; Week 15 conclusions are research-only. No production weights changed.

## Executive finding

The apparent Mike Evans–Deebo Samuel “seesaw” is best described as **a mixture of availability/health, quarterback continuity, opportunity allocation, and catch/explosive-play variance**. These six box-score cases do not establish a causal defensive alignment or route-matching effect.

In the three games in which both were active (Weeks 11, 12 and 14), Evans had 18 targets, 9 catches and 166 yards; Samuel had 20 targets, 15 catches and 187 yards. Samuel’s advantage in total yards is small across this sample and is highly sensitive to explosive receptions. Subtracting each player’s longest catch in each shared game leaves Evans with 84 yards and Samuel with 88. That calculation is descriptive only; it is not a repeatable-yardage estimator.

The clearest repeatable *unit-level* Week 15 matchup signal in the available repository packet is the Chargers’ recent tight-end receiving production allowed. This makes George Kittle a defensible role-level candidate for further review, not a validated prop edge or a guaranteed individual beneficiary. Current route/coverage evidence is insufficient to select Evans or Samuel confidently.

## Schedule, identity and game evidence

The official 49ers schedule lists the relevant games as: Week 6 Washington (Oct. 19); Week 10 Dallas (Nov. 15); Week 11 Minnesota (Nov. 22); Week 12 Seattle (Nov. 29); Week 13 NY Giants (Dec. 6); Week 14 Rams (Dec. 13); Week 15 at the Chargers (Dec. 17, 8:15 PM ET). Sources: [49ers 2026 schedule](https://www.49ers.com/schedule/2026/), [NFL 49ers schedule](https://www.nfl.com/schedules/2026/by-team/san-francisco-49ers), [Chargers Week 15 game release](https://static.clubs.nfl.com/image/upload/chargers/o34ausog4iya8v64jdc5).

The repository contains official NFL gamebook PDFs, text extractions, parsed receiving tables and provenance records for all six requested historical games. The source artifacts are under `data/gamebooks/2026/wk06/2026_06_WAS_SF/`, `wk10/2026_10_SF_DAL/`, `wk11/2026_11_MIN_SF/`, `wk12/2026_12_SEA_SF/`, `wk13/2026_13_SF_NYG/` and `wk14/2026_14_LA_SF/`. The records are official box-score evidence, not route or coverage charting.

### Reconciled receiving ledger

| Week / opponent | QB context and availability | Mike Evans | Deebo Samuel | Keenan Allen | George Kittle | CMC receiving |
|---|---|---:|---:|---:|---:|---:|
| 6 Washington | Purdy; Samuel ruled out | 3-94, 5 targets, long 54 | OUT | Not yet SF | — | — |
| 10 Dallas | Purdy; Evans out; Samuel’s first game back after 3 missed games; Allen newly acquired | OUT | 3-31, 3 targets | 5-61, 7 targets | 6-74, 9 targets | 4-161, 4 targets, long 74 |
| 11 Minnesota | Purdy; Evans and Samuel active | 6-109-1, 7 targets, long 34 | 3-20, 4 targets, long 18 | 3-38, 4 targets | 3-34, 3 targets | 2-13, 3 targets |
| 12 Seattle | Mac Jones started; Purdy out after ankle injury; Evans questionable with Achilles issue | 2-39, 8 targets, long 30 | 6-87, 8 targets, long 29 | 2-13, 3 targets | 2-55, 8 targets | 5-26, 6 targets |
| 13 NY Giants | Purdy returned; Samuel out with shoulder injury | 4-54, 6 targets | OUT | 7-99-1, 7 targets, long 26 | 3-58-1, 5 targets | 5-43-1, 8 targets |
| 14 Rams | Purdy; Samuel returned; Evans had Achilles limitations in the preceding reports | 1-18, 3 targets | 6-80, 8 targets, long 52 | 3-29, 3 targets | 3-20-1, 4 targets | 3-37, 4 targets |

Notation: receptions–yards–touchdowns; target counts are shown separately. A dash means the player was not in the relevant SF role/record, not zero production.

### Interpretation by game

- **Minnesota (W11):** Evans had three more targets and a large yardage result (109 to 20). This is consistent with an opportunity advantage plus conversion, but the box score cannot show whether Minnesota’s coverage, route matchups or designed plan caused it.
- **Seattle (W12):** The target count was exactly eight apiece. Samuel caught 6 for 87; Evans caught 2 for 39. The difference is conversion/yardage on equal recorded opportunities, not target allocation. Mac Jones replaced injured Purdy, and Evans was managing an Achilles issue. Catchable-target quality and alignment are not in the gamebook.
- **Rams (W14):** Samuel had five more targets and 62 more yards. His 52-yard reception accounts for 65% of his 80 yards; excluding that one play leaves 28 yards. This indicates a meaningful explosive-play dependency in this single game, while the 8-to-3 target split still shows a real opportunity difference. It does not establish why the split occurred.
- **Dallas (W10):** Evans was out. Samuel had just returned after missing three games with a hamstring injury; Allen was a new addition. CMC’s 161 receiving yards included a 74-yard catch (87 yards excluding the longest play). This is not a clean Evans–Samuel comparison.
- **Giants (W13):** Samuel was out; Allen led SF with 7 targets and 99 yards. That is consistent with an expanded opportunity in Samuel’s absence, but it cannot prove one-for-one target inheritance.
- **Washington (W6):** Samuel was out and Evans caught a 54-yard pass. Again, an availability control, not a head-to-head comparison.

Official team reports establish major confounders: [Evans was ruled out with an Achilles issue and Samuel returned for Dallas](https://www.49ers.com/news/evans-out-williams-and-greenlaw-questionable-deebo-returns-ahead-of-cowboys-practice-report-sfvsdal); [Purdy was ruled out and Mac Jones started against Seattle, while Evans was questionable](https://www.49ers.com/news/brock-purdy-out-mac-jones-to-start-vs-seahawks-practice-report-seavssf); [Deebo returned to practice after the shoulder absence and Evans remained questionable before the Rams game](https://www.49ers.com/news/no-49ers-ruled-out-four-questionable-vs-rams-practice-report-larvssf). These establish reported status, not exact functional limitation.

## Hypothesis audit

| Hypothesis | Finding | Evidence / limitation |
|---|---|---|
| H1: Defensive alignment vulnerability determines opportunity | **Not established** | No authenticated player alignment-by-play and defensive assignment chart in this evidence set. |
| H2: Coverage/route fit determines efficiency | **Plausible, untested** | W12 has equal targets with different results, but route, separation, catchable-target and coverage data are unavailable. |
| H3: Injury/recovery explains redistribution | **Material confounder; effect unquantified** | Team reports confirm Evans Achilles management, Samuel hamstring return, Samuel shoulder absence/return. No verified route-speed or snap restriction series. |
| H4: Personnel availability explains redistribution | **Supported as context, not causal transfer** | Evans out W10; Samuel out W6/W13; Allen role changed with roster availability. |
| H5: QB preference explains redistribution | **Material confounder** | Mac Jones started W12 while Purdy was out. Other games mainly involve Purdy, but six games are far too few to separate QB preference. |
| H6: Game script / passing volume explains redistribution | **Unresolved** | Box-score passing attempts vary; game-state target splits need play-by-play joins and are not available in the paired ledger. |
| H7: Explosive variance explains apparent seesaw | **Supported descriptively** | W14 Samuel’s 52-yard catch was 65% of his total; removing each player’s longest catch from each paired game yields 84 Evans yards vs 88 Samuel yards. Small sample, no causal inference. |
| H8: Mechanisms interact | **Most consistent account, low certainty** | Availability, QB, target allocation and explosive conversion all change across these games. |

A predictive comparison between baseline usage and expanded feature models was **not estimated**: six games, only three shared appearances, incomplete player-level routes/coverage, and no untouched holdout make a fitted interaction model misleading. No effect size is presented as validated improvement.

## Chargers matchup: what the available packet supports

The Week 15 packet `pregame/packets/2026_15_SF_LAC/packet.json` contains a recent eight-game team-position sample and aggregate passing-zone records. In that packet, the Chargers allowed 77.4 TE receiving yards/game and 10.15 yards/target across the eight-game window; the last five average was 89.8, and last three 91.7. Those are raw, small-sample aggregates, not opponent-adjusted rates or proof of an individual Kittle edge. The packet’s RB receiving allowance was lower (27.5 yards/game, 4.4 yards/target), a relative role-level contrast.

The same packet’s aggregate zone ledger reports short-left 70 attempts at 6.27 YPA, short-middle 64 at 6.91, short-right 77 at 6.27; deep-middle 12 attempts at 22.42 YPA and deep-right 25 at 14.32. The deep samples are small. These are pass-zone totals and cannot be assigned to Evans, Samuel, Allen or Kittle without route/alignment evidence. NFL Next Gen Stats describes route-recognition as tracking-based route classification ([NFL NGS route recognition](https://www.nfl.com/news/next-gen-stats-intro-to-new-route-recognition-model)); the existing repository blueprint documents that complete 2026 route participation and player-linked coverage assignment are not available in its current data.

### Conditional receiver board (research-only, not a wager recommendation)

| Player | Expected targets | Target share | Receptions | Receiving yards | Alignment advantage | Coverage advantage | Injury risk | Primary mechanism |
|---|---:|---:|---:|---:|---|---|---|---|
| George Kittle | Not estimated | Not estimated | Not estimated | Not estimated | Unavailable by verified chart | LAC TE unit-level allowance is a research signal only | Current availability must be refreshed | TE role intersects a recent LAC TE-allowance signal |
| Deebo Samuel | Not estimated | Not estimated | Not estimated | Not estimated | Unavailable | Not established | Monday estimate: limited; shoulder | Motion/YAC and receiving involvement are hypotheses until routes/film verified |
| Mike Evans | Not estimated | Not estimated | Not estimated | Not estimated | Unavailable | Not established | Monday estimate: nonparticipant; Achilles | Boundary/vertical archetype hypothesis, not confirmed matchup fit |
| Keenan Allen | Not estimated | Not estimated | Not estimated | Not estimated | Unavailable | Not established | Refresh required | Slot/possession role hypothesis; target redistribution is conditional |
| Christian McCaffrey | Not estimated | Not estimated | Not estimated | Not estimated | Backfield role is known; route data unavailable | LAC RB receiving allowance is lower in packet | Refresh required | Receiving back outlet; shared opportunity with rushing must be modeled jointly |

The initial qualitative board below remains conditional. Native MC/GR research distributions were subsequently generated and are summarized in the execution supplement. Final injury/inactive status is not yet known. Monday injury estimates in the packet are not final official designations. Indoor venue means outdoor precipitation/wind is not an on-field modifier for this game.

### Personnel scenarios

- **Both Evans and Samuel active, normal workloads:** Keep both as conditional receiving options; Kittle has the clearer unit-level research signal. No forced WR ranking.
- **Evans limited or inactive:** Remove or restrict Evans opportunities only after verified status/role; do not assign every vacated target to Samuel. Allen, Kittle, CMC and other active receivers compete for redistributed volume.
- **Samuel limited or inactive:** Do not automatically transfer his targets to Evans; check Evans’ Achilles status and actual deployment.
- **Both limited/inactive:** Recalculate from confirmed active personnel and current routes/roles; current evidence cannot supply a numerical allocation.
- **All scenarios:** Reconcile target opportunities to team dropbacks and use joint rushing/receiving simulation draws; do not stack duplicate matchup modifiers.

## Required evidence gaps

Unavailable in the authenticated material reviewed for this study: player-level snaps, routes run, route participation, first-read targets, alignment splits, route concepts, catchable targets, separation, air yards for the full six-game sample, per-quarter targets, coverage assignment/shell per play, bracket frequency, 4-man vs blitz effects, first 15 scripted plays, and detailed game-state target allocation. Official gamebooks provide totals and play-by-play, but do not establish those tracking facts. Highlight thumbnails and box-score screenshots are not film analysis.

The existing `analytics/learning_blueprint.py` can construct aggregate QB/defense spatial summaries but explicitly has partial zone coverage and no full player route/coverage join for these records. The current SF–LAC packet has aggregate recent trends, not complete NGS alignment integration. Therefore no exact receiver × route × defensive-zone conclusion or opponent-quality adjustment is claimed.

## Learning-loop disposition

Twelve sourced research notes are ingested through the native Ghost6 memory interface as quarantined, zero-weight records. Repeated ingestion deduplicates. The protected SIM V7 entry point retrieves the notes subject to both availability and record-time cutoffs. The final explanatory-consumer check writes applicable current-opponent context and historical counterexamples into the native matchup report. These notes are not validated numerical adaptations. The detailed evidence and limitations remain attached to each note.

## Execution and acceptance

The native research runs used the protected SIM V7 CLI with frozen board inputs, seed 20261129, and a pre-kickoff cutoff. The official NFL schedule capture confirms the kickoff at 2026-12-18 01:15 UTC. Seven personnel configurations ran at commit 7481c836cef4298023daa56c9b9468c2d2ae1cd8, followed by a baseline run at 2be1fae0759ab300d770ae066f60d87e9a4e4eb8 to verify explanatory consumption. Each run retained 100,000 draws per primary script for MC and GR, plus 100,000 per method in the separately reported residual bucket. The three primary scripts are favorite_controls, competitive and underdog_chases. Across the seven distinct configurations this is 2.1 million primary accepted trials per method, plus 700,000 residual draws per method. The extra explanatory baseline adds 300,000 primary and 100,000 residual per method.

Bias refused calibration eligibility. It is a recalibration layer, not an independent simulation family. Its missing exact-engine chronological calibration evidence remains a blocker. The source board is research-only and not a refreshed injury clearance. No production promotion is made. Raw minus retained draws includes nonmatching and surplus draws; the engine does not separately report invalid-draw counts.

The [native run audit](native_run_audit.json) contains per-cell counts, seeds, hashes, player distributions, scenario inputs, recall IDs and refusal reasons. Compressed original native JSON files are under `native_runs/`. The latest baseline contains the actual recalled-research reasoning in `meta.matchup_intelligence.recalled_research_context`. Code and targeted tests cover this consumer and the GR inactive-opportunity redistribution repair. No validated numerical effect of these research notes is asserted.

## Source manifest

- Official schedule: [49ers](https://www.49ers.com/schedule/2026/), [NFL](https://www.nfl.com/schedules/2026/by-team/san-francisco-49ers).
- Official injury/team reports: [Week 10](https://www.49ers.com/news/evans-out-williams-and-greenlaw-questionable-deebo-returns-ahead-of-cowboys-practice-report-sfvsdal), [Week 12](https://www.49ers.com/news/brock-purdy-out-mac-jones-to-start-vs-seahawks-practice-report-seavssf), [Week 14](https://www.49ers.com/news/no-49ers-ruled-out-four-questionable-vs-rams-practice-report-larvssf).
- Official gamebooks and parsed provenance: repository paths listed above. NFL explains official gamebook availability at [NFL Support: Game Books](https://support.nfl.com/hc/en-us/articles/35869678028180-Game-Books).
- Official NGS route-recognition description: [NFL Next Gen Stats](https://www.nfl.com/news/next-gen-stats-intro-to-new-route-recognition-model).
- Week 15 matchup release: [Chargers](https://static.clubs.nfl.com/image/upload/chargers/o34ausog4iya8v64jdc5).


## Defense-first comparison: full available Weeks 1–14

The table distinguishes the **pregame** sample (strictly before the relevant SF game) from the **retrospective** W1–14 sample. Role ranks are prior usage proxies, not verified depth-chart assignments or alignment. YPT is receiving yards per target. The source CSV lacks a complete player-by-alignment/route/coverage join. Separate Sharp team-level slot/outside snapshots stop at W8 and cannot establish specific player alignments. See [the full role audit](defense_role_audit_w1_14.json) for counts, direction splits, league comparisons and source hash.

| Defense | Pregame games | Pregame WR1 / WR2 / WR3 / TE1 YPT | W1–14 games | W1–14 WR1 / WR2 / WR3 / TE1 YPT | Interpretation |
|---|---:|---|---:|---|---|
| WAS | 5 | 8.89 / 6.76 / 4.67 / 7.97 | 13 | 9.33 / 7.34 / 4.73 / 8.06 | Evans 3–94; Samuel inactive. Availability limits comparison. |
| NYG | 11 | 8.05 / 6.07 / 6.31 / 5.33 | 13 | 8.99 / 6.21 / 8.0 / 5.8 | Allen 7–99 while Samuel was inactive; role inheritance remains uncertain. |
| DAL | 9 | 7.29 / 7.87 / 9.95 / 6.32 | 13 | 7.88 / 9.92 / 9.48 / 6.84 | Secondary roles productive; Allen and CMC contributed, Evans inactive. |
| MIN | 9 | 8.08 / 6.69 / 8.19 / 6.73 | 13 | 9.44 / 5.26 / 8.17 / 7.0 | Evans led despite the WR2 role signal; counterexample. |
| SEA | 10 | 7.1 / 7.06 / 4.06 / 5.79 | 13 | 7.33 / 6.91 / 4.41 / 5.95 | Equal targets for Evans and Samuel; Samuel converted more. QB and health changed. |
| LA | 12 | 7.57 / 7.2 / 8.38 / 5.57 | 13 | 7.49 / 7.54 / 8.47 / 5.54 | WR3 efficiency high; Samuel was WR2, with 52 of 80 yards on one catch. |
| LAC | 13 | 8.23 / 8.45 / 12.56 / 9.62 | 13 | 8.23 / 8.45 / 12.56 / 9.62 | TE and WR3 allowed high YPT; Kittle is a role-level candidate, not a proven edge. |

### What is and is not proven

Dallas's older Sharp snapshot showed slot 11.8 versus outside 7.4 YPT; Seattle showed slot 3.8 versus outside 7.5; the Rams snapshot showed 7.7 versus 6.2. These are historical team-level splits through W8, not current player-specific tracking. The full role ledger above extends the sample without pretending that role rank equals slot/outside deployment. The Chargers' pregame role ledger has WR3 12.56 YPT on 36 targets and TE1 9.62 on 52, compared with WR1 8.23 on 78. These are unadjusted descriptive rates, not projected target shares.

**Conclusion.** Defensive vulnerabilities are useful for identifying plausible receiving roles, but the evidence does not establish that SF intentionally selected a specific receiver to exploit them. Minnesota and Seattle are counterexamples to a simple defense-first selection rule. Seattle had equal targets, while the Rams had an opportunity shift plus one long reception. Personnel, quarterback continuity, injuries and conversion variance remain competing explanations. No current measured coverage assignment or exact route alignment is available to isolate the cause. Kittle's TE role is the clearest role-level LAC hypothesis; receiver-specific certainty is unavailable.

## Native simulation supplement

Competitive-script means and receiving-yard P25 / median / P75 from the final explanatory baseline. These are conditional distributions, not betting probabilities or guarantees. The raw archives also contain other scripts and unconditional outputs.

| Player | MC targets | MC receiving yards mean (P25 / P50 / P75) | GR targets | GR receiving yards mean (P25 / P50 / P75) |
|---|---:|---|---:|---|
| Mike Evans | 4.10 | 40.7 (13.9 / 33.0 / 59.2) | 4.33 | 53.3 (22.9 / 46.9 / 76.8) |
| Deebo Samuel Sr. | 2.96 | 23.2 (4.8 / 17.2 / 34.6) | 2.25 | 14.2 (7.0 / 13.0 / 20.9) |
| Keenan Allen | 3.32 | 28.1 (5.4 / 20.7 / 41.8) | 0.97 | 10.0 (0.0 / 0.0 / 17.0) |
| George Kittle | 5.26 | 45.6 (19.9 / 39.1 / 64.0) | 6.82 | 60.9 (36.9 / 55.8 / 79.8) |
| Christian McCaffrey | 3.66 | 25.8 (3.3 / 16.4 / 38.1) | 4.70 | 41.6 (16.0 / 27.9 / 65.8) |

### Personnel sensitivity

Competitive mean targets. Inactive players are excluded from simulation and displayed as zero workload. Limited means half of the board target weight, a hypothetical scenario. Remaining opportunities are reallocated within the team; it is not a medical forecast.

| Scenario | Evans MC / GR | Samuel MC / GR |
|---|---:|---:|
| board_baseline | 4.10 / 4.33 | 2.96 / 2.25 |
| evans_limited | 2.06 / 2.07 | 3.25 / 2.00 |
| evans_inactive | 0.00 / 0.00 | 3.32 / 2.17 |
| samuel_limited | 4.37 / 4.27 | 1.49 / 0.92 |
| samuel_inactive | 4.38 / 4.43 | 0.00 / 0.00 |
| both_limited | 2.08 / 2.07 | 1.50 / 0.92 |
| both_inactive | 0.00 / 0.00 | 0.00 / 0.00 |

The GR research-only inactive redistribution path was repaired after a diagnostic showed excluded-player opportunities were not being reassigned. Its conservation regression test passes. This does not establish that the numerical models predict the correct beneficiary.

### Verification and reproduction

The targeted suite passed 17 tests covering role audits, native reasoning recall, chronology, personnel workloads and GR redistribution. The native CLI ran at the two revisions recorded in the audit. The archive files contain native distribution summaries and execution receipts, not every individual trial. No live market price or player-specific coverage assignment was certified.

Use the bundled repository environment and the protected entry point `python -m engines.sim_v7.cli run --game 2026_15_SF_LAC --n 100000 --seed 20261129 --as-of <pre-kickoff-UTC> --out <new-output-directory>`. For a replay of the archived recall, initialize an isolated `GHOST6_STATE_DIR` and ingest the reconciled research through `ghost6.intake.ingest_reconciled_intakes` before the cutoff. The memory record-time guard intentionally excludes later backfills from earlier forecasts. Personnel JSON is embedded in the audit; pass it with `--personnel` for scenario runs. Reproducing the historical receipt IDs requires the original memory snapshot and timestamp.

## Additional methods

[Spatial and DOOE execution results](additional_methods_report.md) include native output bundles, invariants and a cross-method comparison.
