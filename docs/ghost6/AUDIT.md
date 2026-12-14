# Ghost6 intelligence infrastructure audit (2026-12-14)

Scope: `GhostPapii21/nfl-matchup-database` main at `11657d39`, open PRs #290, #291, #292, #293 (read from
their branches), merged #286 and #288, all 28 workflows, and `GhostPapii21/sportsbook-odds-bridge` main at
`b951476` (read only). Linear and the Render dashboard/logs were **not** reachable from this session (no
credentials), so they are listed as unaudited rather than guessed at.

Everything below was checked against files or command output in this checkout. Where a claim comes from
another PR's write-up rather than my own check, it says so.

## 1. How data travels (dependency graph)

```mermaid
flowchart LR
  subgraph Acquire
    A1[nflverse games / pbp / stats<br/>nfl-season-data, nfl-pbp-log]
    A2[ESPN same-day pbp + status]
    A3[Odds: FanDuel/DK/Pinnacle<br/>nfl-direct-lines, odds_history]
    A4[NFL gamebooks PDF -> combined CSV]
    A5[Weather NWS, injuries, depth charts]
  end
  subgraph Intelligence
    B1[dashboard/data boards<br/>rebuilt in place, also after kickoff]
    B2[positional_memory_2026.json]
    B3[team_style_memory w1-13]
    B4[blueprint theses<br/>frozen per game]
    B5[edge_reliability.json]
  end
  subgraph Forecast
    C1[sim_v7 protected run]
    C2[sunday_slate_engine]
    C3[rico_slips generator]
  end
  subgraph Grade_and_learn
    D1[gamebook grader<br/>grading/results]
    D2[sim.grade_theses -> blueprint_ledger]
    D3[run_learning_cycle -> native ledger]
    D4[PR 292 final_watch + film intake]
  end
  subgraph Memory
    E1[(native ledger.json<br/>authoritative)]
    E2[(lessons_shadow.json<br/>second store)]
    E3[(Ghost6 journal<br/>research/ghost6_state)]
  end
  A1 & A2 & A3 & A4 & A5 --> B1
  A4 --> B2
  B1 --> C1 & C2 & C3
  B2 --> C1
  B4 --> C2
  B5 --> C2
  C2 --> B4
  A1 --> D1 & D2 & D3
  D3 --> E1
  D3 -. persist_learning_state.sh .-> E2
  E1 --> C1
  E1 -- ingest --> E3
  P290[PR 290/291 intake] -- ingest + reconcile --> E3
  E3 -- mandatory recall --> C1 & C2 & C3
  E3 --> G[GraphQL / service layer]
  B1 -- git history (point-in-time) --> G
  D4 -. not merged .-> E1
```

### Where information disconnects (each one checked)

| # | Break | Evidence | Status |
|---|---|---|---|
| 1 | Boards are rebuilt after kickoff, so any reader of `dashboard/data/<game>.json` for a past game reads post-kickoff data | NO@CAR board commits 06:03Z, 14:43Z, then 19:39Z (kickoff 18:00Z) | Ghost6 reads boards only through git history (`ghost6/pit.py`) |
| 2 | Native ledger has no Week 14 grades | weeks graded 2-13; 0 wk14 grades on 12-14 | Open: learning cycle not run for wk14. Recall marks `learning_freshness` stale |
| 3 | PR 290/291 intake lived only on branches | `git show` on both branches | Ingested into Ghost6 memory, reconciled, recalled (section 3) |
| 4 | PR 292 role cards, film intake, final watcher not on main | PR 292 open | Ghost6 does not touch its files; integration contract in GRAPHQL.md |
| 5 | Render never persisted learning state | `git ls-remote origin data/learning-state` is empty | Blocked on configuration (README, section Configure) |
| 6 | `persist_learning_state.sh save` overwrites the state branch with this environment's whole files | script copies files then pushes | Lost-update risk once both environments write: a save from one erases lessons the other wrote since its restore. Ghost6 journal is per-writer and append-only, so merges are unions |
| 7 | Two lesson stores | native `ledger.json` and `learning/lessons_store/lessons_shadow.json` both persisted | Report only (owner: learning loop) |
| 8 | Three job systems | `sunday/jobs.py` (sqlite), PR 292 `final_watch` state machine, `ghost6.jobs` | `ghost6.jobs` is the shared reliability layer; contract below for the other two |
| 9 | Slip generator defaults to Week 13 games and `reads_w13` | `rico_slips/generate.py` defaults | Guarded: stale reads -> RESEARCH_ONLY, past games -> BLOCKED |
| 10 | Two orphaned artifacts | `lesson_chronology.json`, `team_style_memory_2026_w1_13` have no code consumer on main | Listed in manifest |

## 2. Findings list (Phase 1 categories)

* **Implemented, no consumer / stored, never retrieved:** `research/learning_memory/chronology.json`,
  `research/team_style_memory_2026_w1_13.json.gz` (manifest: `docs/ghost6/intelligence_manifest.json`).
* **Learning modules not called on live paths:** `learning_memory.activation_refusal` runs only when
  `require_validated_activation=True`; no live caller passes it, so the 3 active lessons are applied
  (206 research applications) without an activation timeline. `production_weight_changed` stays False, so
  this affects research probabilities, not production weights.
* **Duplicate systems:** see rows 7 and 8 above.
* **Broken files:** `tools/sunday_sim_orchestrator.py` and `tools/sunday_defensive_runner.py` are committed as
  base64 text and fail to parse (`python -c "import ast;ast.parse(open('tools/sunday_sim_orchestrator.py').read())"`).
  Owner: Codex (orchestration). Not changed here.
* **Race condition (fixed):** `sunday/jobs.py` `claim()` did SELECT then UPDATE without checking the row
  count, so a second worker could be handed a job already leased to the first. Fixed;
  regression test `ghost6/tests/test_sunday_jobs_claim.py` fails before the fix and passes after.
* **Incorrect timestamps / possible leakage:** 52 of 54 lessons carry
  `time_basis = official_gamebook_date_17z_proxy_not_parsed_local_kickoff`. A 1:00 PM ET December game kicks
  off at 18:00Z and a night game ends after 03:00Z next day, so a 17:00Z proxy makes evidence look available
  hours before it existed. Owner: learning loop. Ghost6 uses real ET->UTC kickoffs (`ghost6/schedule.py`).
* **Inconsistent identifiers:** official gamebook tables use GSIS club codes (`ARZ`, `BLT`, `CLV`, `HST`) while
  nflverse game ids use `ARI`, `BAL`, `CLE`, `HOU`. The first Saints reconciliation failed on exactly this.
  Ghost6 maps them (`ghost6/intake.py:GSIS_TO_NFLVERSE`). Any other join on gamebook `team_abbr` should too.
* **Lesson integrity (all 54 lessons, `docs/ghost6/lesson_verification.json`):** 0 of 54 pass all 14 fields.
  Missing on every lesson: play-level evidence ids and links to the forecasts that produced them;
  counterexamples are counts (`oppose_n`), not identified cases. 34 lessons have opposite signs for
  `weight` and `gradient_weight` (may be intentional; reported to the owner, not changed). No duplicates
  (PR #286 fix holds); 4 claims have two evidence versions (history, not copies).
* **Silent failures:** `continue-on-error` appears in 4 workflows (gameday-gate 1, pbp-log 3, season-data 3,
  pregame-packets 4). PR #292 documents that one of these hid the Week 14 review failure.
* **Missing scheduled triggers:** none for reconciliation of jobs/memory before this PR (added
  `.github/workflows/ghost6-reliability.yml`, every 3 h).
* **Week/season boundaries:** Ghost6 defines a week by its games (first kickoff to last result), so
  Wednesday, Friday, Saturday, international and holiday games stay in their own week; playoff weeks use
  `game_type` WC/DIV/CON/SB. Tested with synthetic playoff, Christmas, London and Saturday games.

## 3. PR 290 / 291 / 292 consumption (Phase 4)

A copied JSON file is not counted as ingestion. What was done:

| Source | Parsed | Validated | Reconciled vs official record | In memory | Recalled |
|---|---|---|---|---|---|
| PR 290 score recap | yes | yes | 9 of 9 final scores match the schedule results | `external_evidence` | n/a |
| PR 290 intraday candidates (8) | yes | yes | user-reported partial numbers, kept unverified | 8 `external_lesson`, quarantined, weight 0 | by team |
| PR 291 Saints block | yes | yes | 7 of 7 tertiary receiver lines match official gamebooks / pbp | `team:NO:defense:receiving_redistribution` | mandatory for every NO game |
| PR 292 reconcile (RB 107.8 + 36.8) | cited | - | per PR 292 write-up, not re-derived here | in Saints lesson evidence | - |

The Saints lesson carries the corrected distinction: opponent WR3 by pregame role over his average does
**not** hold (5 of 5 under); top-2 WR squeeze with share moving to TE/RB held 3 of 5 (W10-12) and broke in
W13 (GB) and W14 (CAR). It is recalled for `2026_15_NO_TB` (test `test_saints_lesson_is_recalled_for_next_saints_game`).

## 4. Intelligence consumption manifest (Phase 5)

Generated by `python -m ghost6 manifest --out docs/ghost6/intelligence_manifest.json` (consumers found with
`git grep`, so it updates itself). 27 artifacts; orphaned: `lesson_chronology`, `team_style_memory`;
only on unmerged branches: PR 290, PR 291, PR 292 role cards and film notes, PR 293 highlights. No numerical
modifier was activated.

## 5. The 11 baseline test failures (Phase 11)

Reproduced on PR 292's branch with full test requirements: `11 failed, 2490 passed, 50 skipped` (13 min).
On main alone the root suite does not collect (no root `conftest.py` until PR 292 merges). None were
weakened. None are in Ghost6's ownership; each has a cause and an owner:

| Tests | Cause | Owner / fix |
|---|---|---|
| `data/historical/period_w1_8/tests/test_source_artifacts.py` (2) | reads `data/raw/manifest.json`, never committed | data: commit the raw manifest or move to an archived suite |
| `data/historical/playlogs/tools/test_game_scripts_wk8.py` (1) | reads `audits/pff_reference_2026-11-01/espn_sb_wk8.json`, never committed | data: same |
| `sunday/tests/test_stack.py` (4) | asserts nflverse kickoffs disagree with the official schedule; nflverse has since been corrected, so the expected conflict no longer exists in live data | Codex: pin a frozen copy of the old games file as the fixture |
| `sunday/tests/test_acceptance_join.py` (1) | asserts 16 lock-book games; the live ledger now has 35 | Codex: pin the fixture |
| `sunday/tests/test_script_models.py::test_packet_build_does_not_run_script_models_unless_asked` | parameter `include_script_models` no longer exists on the packet builder (removed around merge `052d3904`) | Codex: restore the opt-in flag or update the contract deliberately |
| `sunday/tests/test_sunday.py` (2) | DEN-PIT replay now returns BLOCKED instead of PARTIAL and the real-slate run writes no `index.json`; both read live mutable data | Codex: same pinning; then re-check the BLOCKED reason |

Repro: `python -m pytest -q <test id>` on PR 292's branch (needs its root conftest).

## 6. sportsbook-odds-bridge (Grok's way in)

* It is a remote MCP server (`server.py`, 30+ `@mcp.tool()` tools, OAuth "for Grok", Dockerfile, optional
  Postgres package store). No GraphQL there either.
* It has **no live connection to this repository's intelligence**: the only references are two workflows
  that `curl` Week 9 CSVs pinned to commit `101d4cc4` (2026-11-08). It never reads the learning ledger,
  lessons, frozen theses, recall receipts or boards. That is the biggest disconnect for Grok.
* Recommended integration (not done here, it is a change to Grok's server): add thin MCP tools that call the
  Ghost6 GraphQL endpoint with a `reader` token (`relevantLessons`, `gameIntelligence`, `frozenForecasts`,
  `marketPrices`, `recallPreflight`). Contract: `docs/ghost6/GRAPHQL.md`.

## 7. Not audited

Linear issues, Render services and logs (no access from this session).
