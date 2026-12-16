# Week 15 player-role data coverage (research only)

Projection readiness and all production weights unchanged. Source: published [#316](https://github.com/GhostPapii21/nfl-matchup-database/pull/316) `runs/matchup12/pregame_2026_wk15/players.csv` (Git blob `1113cbd19b05cdd7b512eee6deeabff836be3ba8`, branch head `908cd0aaf9596e9d640774b628b7dafd2046c785`). This is coverage of existing feature rows, not evidence of all game-day roster eligibility, not a pregame lock, and not a rerun of the 31/60 breakout experiment.

**Coverage:** 344 rows across 32/32 teams; 94 RB, 149 WR, 101 TE. A QB-labeled spray source is available for 284 rows on 26 teams; 60 rows from ARI, ATL, CLE, IND, NO, PIT use team fallback despite a listed QB ID. Seven-appearance CPOE/CROE-related output (`croe_l7`, catch rate over expectation) is blank on 14 rows. Populated columns do not establish raw denominator, player-route coverage or reliable alignment.

| Team | RB | WR | TE | QB/team spray |
|---|---:|---:|---:|---|
| ARI | 2 | 3 | 4 | team |
| ATL | 2 | 5 | 3 | team |
| BAL | 3 | 4 | 4 | qb |
| BUF | 3 | 5 | 4 | qb |
| CAR | 2 | 4 | 3 | qb |
| CHI | 3 | 5 | 3 | qb |
| CIN | 2 | 5 | 4 | qb |
| CLE | 2 | 5 | 3 | team |
| DAL | 3 | 5 | 3 | qb |
| DEN | 4 | 5 | 3 | qb |
| DET | 2 | 4 | 3 | qb |
| GB | 3 | 6 | 3 | qb |
| HOU | 2 | 5 | 3 | qb |
| IND | 2 | 5 | 3 | team |
| JAX | 4 | 5 | 4 | qb |
| KC | 2 | 5 | 3 | qb |
| LA | 2 | 4 | 3 | qb |
| LAC | 4 | 4 | 3 | qb |
| LV | 4 | 5 | 3 | qb |
| MIA | 4 | 5 | 2 | qb |
| MIN | 4 | 5 | 3 | qb |
| NE | 4 | 4 | 3 | qb |
| NO | 3 | 4 | 3 | team |
| NYG | 4 | 5 | 3 | qb |
| NYJ | 3 | 4 | 3 | qb |
| PHI | 3 | 5 | 4 | qb |
| PIT | 3 | 5 | 3 | team |
| SEA | 4 | 4 | 3 | qb |
| SF | 3 | 5 | 3 | qb |
| TB | 3 | 5 | 3 | qb |
| TEN | 2 | 4 | 2 | qb |
| WAS | 3 | 5 | 4 | qb |

## Existing code and limitations
- [#314](https://github.com/GhostPapii21/nfl-matchup-database/pull/314): `engines/receiver_redistribution.py` already has depth/YAC/FTN-informed roles (vertical, intermediate possession, YAC/screen, contested, short/seam TE, receiving RB; at least 10 profile observations). The branches are ordered, so a receiver can meet several archetypes but gets one label. Missing contested/screen share defaults to zero in the classifier; measured alignment is explicitly unavailable and routes are snap-derived estimates. Treat contested/slot as unavailable without direct evidence, not infer slot from shallow/middle depth. Existing redistribution allocates the requested lost share only to unaffected receivers and tolerates loss when no recipient is supported; use explicit residual before claiming team-wide conservation.
- [#316](https://github.com/GhostPapii21/nfl-matchup-database/pull/316): `features.py`, `usage.py`, and `compatibility.py` already provide rolling usage, QB/team target-zone mix, vacated targets/carries and measured opportunities. Live Sharp snapshots are not historical fit features. `taxonomy.py` is miss diagnosis, not pregame archetype classification. The exported player panel has no direct alignment, route, contested opportunity, contact, or pass-block denominator columns. `dashboard/rb_equations.py` already exposes lane allocation, contact effects, explosive buckets, carry/target budget and joint rushing/receiving; these do not prove available per-player evidence.
- [#317](https://github.com/GhostPapii21/nfl-matchup-database/pull/317): fine-depth research/target-location ceiling, not equivalent to receiver pre-snap alignment or verified assignment. Changed-file receipt names the module; exact blob retrieval returned 404 in this connector, so fine-grid internals are not certified here. #318/#319 are merged Week 14 grading/recall; #320 is open gamebook reconciliation, not an archetype denominator source.

## Before fitting a candidate
Retain numerator, denominator, distinct games, observed timestamp, source identity, and measured-vs-proxy flags per row. Vertical: known-depth targets; possession: intermediate targets and catchable opportunities; YAC: completed catches with measured YAC (screen share separate); contested: charted catchable contested opportunities (not all targets); slot separator: measured slot routes with alignment and separation attribution; receiving RB and TE: targets and routes by role, not snaps passed off as routes. RB lanes: charted carries by lane vs unclassified carries; contact and pass pro require independent observed attempts. QB preference: intended throws under the named QB, and mark fallback separately. Leave unsupported axes null, keep roster and film cohort boundaries explicit, and do not substitute zero or season-end snapshots.

## Reproduce and regression-check

From a checkout with the authorized GitHub source available, fetch PR #316's commit and extract the exact CSV blob:

```sh
git fetch origin 908cd0aaf9596e9d640774b628b7dafd2046c785
git show '908cd0aaf9596e9d640774b628b7dafd2046c785:runs/matchup12/pregame_2026_wk15/players.csv' > /tmp/week15-published-players.csv
git hash-object /tmp/week15-published-players.csv  # 1113cbd19b05cdd7b512eee6deeabff836be3ba8
python research/week15_role_inventory/verify_inventory.py /tmp/week15-published-players.csv
```

The source CSV is not duplicated here. Reproduction verifies the input blob, re-runs the generator, and checks exact output bytes, low-sample behavior and explicit unknowns. #317 is separately pinned at `3b05eb43cf33b2841e3bcab84dbde9b8de469d8e`.
