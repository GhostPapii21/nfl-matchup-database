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
| 14 Rams | Purdy; Samuel returned; Evans had Achilles limitations in the preceding reports | 1-18, 3 targets | 6-80-1, 8 targets, long 52 | 3-29, 3 targets | 3-20-1, 4 targets | 3-37, 4 targets |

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

No numeric target/yardage forecasts are asserted because the currently available packet is not an authenticated player-level simulation receipt, final injury/inactive status is not yet known, and this research branch does not establish paired MC/GR distributions. Monday injury estimates in the packet are not final official designations. Indoor venue means outdoor precipitation/wind is not an on-field modifier for this game.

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

Two research-only notes are added to `research/learning_memory/research_intake/sf_lac_receiver_redistribution_2026.json`. They preserve (1) the multi-cause, uncertainty-aware paired-game finding and (2) the limited LAC TE-allowance signal with counterexamples and applicability caveats. They carry no production numerical weight. The existing `engines/matchup_recall.py` selects research intake notes when a note's team list intersects the matchup teams; thus this SF/LAC note is discoverable for the SF–LAC matchup (and may also be recalled for a future matchup involving either team). This is recall availability, not proof that native simulation consumed it or changed a forecast. Promotion requires complete player-level evidence and independent chronological validation.

## Execution and acceptance

- The current workspace's bundled `outputs/nfl.py` workflow was attempted with an explicit pregame as-of (2026-12-15 12:00 ET) and 100,000 trials. It stopped before simulation with `ValueError: Unreviewed code/spec/config inventory change` from `workflow_control.contract.verify_lock()`. This is a separate local workflow checkout, not a run against this GitHub branch; the lock was not bypassed or modified.
- No MC/GR/third independent family execution receipt was produced for this study. Bias is not counted as an independent family. No simulation, market probability or outcome is fabricated.
- The research artifacts are data-only; repository CI is the required validation. Production readiness remains false.
- Branch: `research/sf-lac-receiver-redistribution-20261215`, based on main `6bf87f974937edd9b826236a67d94270413ef8cf`.

## Source manifest

- Official schedule: [49ers](https://www.49ers.com/schedule/2026/), [NFL](https://www.nfl.com/schedules/2026/by-team/san-francisco-49ers).
- Official injury/team reports: [Week 10](https://www.49ers.com/news/evans-out-williams-and-greenlaw-questionable-deebo-returns-ahead-of-cowboys-practice-report-sfvsdal), [Week 12](https://www.49ers.com/news/brock-purdy-out-mac-jones-to-start-vs-seahawks-practice-report-seavssf), [Week 14](https://www.49ers.com/news/no-49ers-ruled-out-four-questionable-vs-rams-practice-report-larvssf).
- Official gamebooks and parsed provenance: repository paths listed above. NFL explains official gamebook availability at [NFL Support: Game Books](https://support.nfl.com/hc/en-us/articles/35869678028180-Game-Books).
- Official NGS route-recognition description: [NFL Next Gen Stats](https://www.nfl.com/news/next-gen-stats-intro-to-new-route-recognition-model).
- Week 15 matchup release: [Chargers](https://static.clubs.nfl.com/image/upload/chargers/o34ausog4iya8v64jdc5).


## Correction: defense-first receiver-role matchup review

This section addresses the missing comparison directly: first characterize what each defense had allowed **before the 49ers played it**, then compare that with the 49ers' pregame role labels and the official result. It does not use the defense's later Week 13/14 profile to pretend those later results were known earlier.

**Role definitions:** the archived weekly role ledger ranks active roster receivers by prior season-to-date target share. It is a usage proxy, not a verified weekly depth chart. The separate team snapshots group receivers by aDOT buckets. Those labels do not prove slot/outside alignment. Slot/outside rates below are separate team-level Sharp Football snapshots; they are not player-to-alignment joins. The defense-role card is [here](https://github.com/GhostPapii21/nfl-matchup-database/blob/main/research/defense_role_cards/cards_2026_wk13.json), its pregame role inputs are [here](https://github.com/GhostPapii21/nfl-matchup-database/blob/main/research/defense_role_cards/pregame_roles_2026.csv), and the archived Weeks 1-8 team snapshots are [DAL](https://github.com/GhostPapii21/nfl-matchup-database/blob/main/data/redistributable/teams/DAL.json), [SEA](https://github.com/GhostPapii21/nfl-matchup-database/blob/main/data/redistributable/teams/SEA.json), and [MIN](https://github.com/GhostPapii21/nfl-matchup-database/blob/main/data/redistributable/teams/MIN.json).

### Pregame defensive profile versus the 49ers result

| Opponent / cutoff used | What the defense profile said before SF | SF player role / actual result | Matchup read |
|---|---|---|---|
| **Dallas, W10** — archived DAL team snapshot covers W1-8 only (the snapshot ends before the Dallas game; W9 is missing) | Strongest signal was **secondary WR roles and slot/intermediate production**: WR2 allowed 10.77 yards/target (31 targets; +2.57 vs league); WR3+ 8.79 (47; +1.12). Sharp snapshot: slot 11.8 YPT vs outside 7.4. Intermediate 8-13 aDOT: 9.06 YPT (+1.10); deep: 8.19 (-0.75). | Evans was inactive. Pregame role ledger has Samuel as WR1 for W10 after his missed games, and Allen as WR5/newly added. Official result: Samuel 3-31 on 3 targets; Allen 5-61 on 7; Kittle 6-74 on 9; McCaffrey 4-161 receiving on 4 targets, including a 74-yard catch. | The **unit-level weakness did not identify the leading SF beneficiary**. The slot/secondary-WR signal did not establish that Samuel or Allen would benefit. Samuel received three targets and Allen seven; their exact alignments are unverified. McCaffrey's 161 is a separate receiving-back result and is dominated by one 74-yard play. No Evans comparison is possible. Because W9 is not in the frozen snapshot and exact game-specific SF alignment is unavailable, confidence is limited. |
| **Minnesota, W11** — archived MIN snapshot covers W1-8 only (W9-10 are missing) | Best receiver allowance was **WR2**, 10.06 YPT (34 targets; +1.86 vs league), while WR1 was 7.18 (-0.98) and WR3+ 4.87 (-2.80). Deep aDOT bucket was 9.49 YPT (+0.55); deep-middle was 20.64 on only 11 targets (+5.74), while intermediate and short/YAC were below league. | Pregame role ledger: Evans WR1; Samuel WR2. Result: Evans 6-109 on 7 targets; Samuel 3-20 on 4. | This is a **counterexample to a simple role-based prediction**: the stronger pregame role allowance was WR2, but WR1 Evans produced the clear breakout. The small deep-middle sample could be a tactical route hypothesis only if route/direction evidence confirms Evans attacked that lane; it does not. Defense-wide weakness alone did not explain who won the matchup. |
| **Seattle, W12** — archived SEA snapshot covers W1-8 and therefore includes the earlier W5 SF-Seattle meeting, but lacks W9-11 | Seattle played zone on 90% in the Sharp snapshot; slot allowed 3.8 YPT vs outside 7.5. By pregame role: WR1 5.68 YPT (-2.48 vs league), WR2 8.21 (about league), WR3+ 5.53 (-2.14), TE1 5.41 (-1.98), RB 5.08 (-0.53). By aDOT archetype, deep was 9.24 (+0.30); intermediate 4.57 (-3.39); short/YAC 5.35 (-1.12). **Direct W5 matchup evidence available before W12:** Evans 6-113 on 7; Samuel 2-21 on 3; Kittle 5-24 on 6. | Pregame role ledger: Evans WR1; Samuel WR2; Kittle TE1. W12 result: Evans 2-39 on 8, Samuel 6-87 on 8, Kittle 2-55 on 8. Mac Jones started with Purdy out; Evans was listed questionable with Achilles symptoms. | This was **not a target-share seesaw**: Evans and Samuel had equal target counts. It was a result/efficiency reversal against both Seattle's W1-8 profile and the prior direct meeting, which had favored Evans. Kittle's 55 on 8 also ran against the earlier TE suppression profile. Possible explanations include target quality, quarterback change, health and tactical adjustment. The available evidence does not isolate which. W12 was a counterexample, not confirmation of a Seattle slot weakness. |
| **LA Rams, W14** — use the as-of-W13 role card (12 games, W1-13 before SF; the W14 card is postgame and is excluded from this pregame profile) | Full pregame role-card season: WR1 39.1 receiving YPG on 5.17 targets, -14.4 yards/game versus those players' own pregame norms; WR2 35.4 on 4.92, -2.3; WR3 29.3 on 3.5, +16.0; TE1 30.2 on 5.42, -18.7; RB1/RB2 were +6.1/+7.2 vs own norms. Last five retained the pattern: WR1 -8.6, WR2 -2.9, WR3 +17.7; TE1 -6.5. | Pregame role ledger: Evans WR1, Samuel WR2, Allen WR3, Kittle TE1. Result: Evans 1-18 on 3; Samuel 6-80 on 8, including a 52-yard catch; Allen 3-29 on 3; Kittle 3-20 on 4; CMC 3-37 on 4. | The Rams' pregame profile said **do not assume production flows to the opponent's WR1 or TE1; WR3 and backs had the better relative production pattern**. It did not specifically predict a WR2 Deebo breakout: the 80 yards were +47 vs Samuel's pregame 33-yard norm, and 52 yards (65%) came on one reception. This was a real opportunity shift (8 targets vs Evans' 3) plus a highly explosive conversion. The defense profile correctly warned against a simple WR1/TE1 assumption, but did not identify Samuel as the beneficiary. |

### What this says about the Evans–Samuel seesaw

The evidence now supports a more specific conclusion than the earlier box-score-only summary:

1. **Dallas:** pregame weakness leaned slot/secondary WR roles; Evans was out; the role signal did not by itself identify Allen over Samuel, and CMC's spike was one long catch.
2. **Minnesota:** pregame profile leaned WR2, but WR1 Evans was the explosive winner. That is a direct counterexample to “defense vulnerability picks the receiver.”
3. **Seattle:** pregame data and the previous head-to-head both favored Evans' outcome profile, but W12 had equal targets and Samuel converted far better. This is the clearest production-efficiency reversal; quarterback and Evans health changed.
4. **Rams:** the W1-13 card warned that WR1/TE1 production was running below player norms while WR3 and backs were outperforming their own norms. W14 shifted targets to Samuel (then WR2), and his total depended heavily on the 52-yard play. The pregame card identified a *role redistribution risk*, not the exact winning player.

So the seesaw is **partly matchup-related at the defense/role level, but not reliably explained by it at the individual receiver level**. Target allocation and conversion are different mechanisms. The strongest defense-first evidence is Dallas's slot/WR2-3 profile and the Rams' recurring WR3/secondary-role allowance; Seattle's W12 result differs from the prior head-to-head and cannot be attributed to a measured alignment advantage; Minnesota contradicts its WR2 role signal. Injury/availability and quarterback continuity explain important context, but exact causality remains unproven.

### Alignment and causal limits

The requested slot-versus-outside player correlation remains unverified in the available records. Sharp's Dallas/Seattle values are defense-level splits, not “Mike Evans aligned outside against corner X” joins. The role cards' archetypes use aDOT bands; aDOT is not route type or formation alignment. Official gamebooks establish target/reception/yardage totals, not snap alignment, route family, first read, separation, coverage assignment, bracket rate or catchability. The Rams role card is a prior-usage ranking, with weekly active-roster filtering, not formation alignment. We therefore do **not** relabel Deebo as slot-only or Evans as outside-only for these exact games without tracked alignment data.

The historical pregame archive is also uneven: Dallas, Seattle and Minnesota frozen team snapshots stop at Week 8; Weeks 9-11 were not available in those files. Using the later Week13/14 aggregates to fill that gap would leak postgame information into the earlier matchup. For the W14 Rams analysis, the as-of-W13 card legitimately includes W1-13. No W14 Rams results were used to construct its pregame profile.

### Learning disposition

This defense-first audit is retained as a **research-only counterexample bundle**, with zero numerical weight. It should teach the recall layer to retrieve defense role allowances and their counterexamples separately from receiver opportunity and efficiency. It does not license a Rams, Seattle, Dallas or Minnesota adjustment for a different opponent, and it does not validate a slot/outside effect. Production use requires a frozen pregame role/alignment join, sufficient games and chronological out-of-sample lift.
