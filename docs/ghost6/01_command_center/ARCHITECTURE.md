# Architecture

```mermaid
flowchart LR
  S[Sources: game books, play data, rosters, weather, books] --> P[Pregame packet]
  P --> B[Game board JSON]
  L[(Lesson memory: data/learning-state)] --> R[Recall receipt]
  R --> T[Tactical V5 and Rushing V4]
  B --> T
  R --> E[Simulations: mc, gr, sp]
  B --> E
  T --> G[Game bundle, write-once]
  E --> G
  G --> F[After the final: grade, review, learn]
  F --> L
```

| Runs where | What | When (UTC) |
|---|---|---|
| Render cron `nfl-autonomous-learning-research` | Learning cycle, saved state, boards, simulations, receipts | 12:00 daily |
| GitHub Actions `nfl-final-watch` | Detects finals, grades, learns, film when keys exist | every 20 minutes in game windows |
| GitHub Actions `nfl-pregame-packets`, `nfl-direct-lines`, `nfl-gameday-gate` | Packets, prices, inactives, locks | several times a day |

**Two places hold state.** Code and dated data are on `main`. Current learning memory, run receipts and game bundles made by Render are on the branch `data/learning-state`, written only by `tools/persist_learning_state.sh`, which refuses to save over a newer copy.

**Cross-category dependencies**

- The boards (05) need recall (07) and the game board (05), which needs the packet (08).
- The simulations (06) need the exact roster the board used (02), a proven starting quarterback (03) and recall (07).
- Opportunity (04) is computed inside the simulation engines (06).
- Learning (07) needs final results (02) and the original packet (08).

**Certification.** Every stage writes a receipt. One failed or missing stage gives `PRODUCTION_CERTIFICATION=BLOCKED`, while research output is still kept.
