# Exact market acceptance evidence (2026-12-10, no production promotion)

Earlier reports counted 1,680 numeric-price win/loss rows without proving that the grade's market selection and price came from the elected pregame lock. The report now binds the originally archived packet's SHA-256, commit timezone, selection side, exact book/line/price, quote and packet timing, and final box result. Identical quotes repeated by multiple samplers count once. Confidence intervals use 20,000 deterministic whole-game bootstrap draws with spot-weighted denominators, not independent quote rows.

The Dec 10 bulk packet refresh cited by legacy rows was not used as pregame evidence. For the eight remaining candidate games, the original packet bytes were found in each lock's original code revision and matched all eight packet SHA-256s. Final ESPN box scores were captured independently for the same eight event IDs and exact final team scores. The previously archived copies were pregame headers with no player actuals; they are retained unmodified. See the separate `grading/results/sources/market_evidence_final/RECOVERY_MANIFEST.json` for the normalized-file hashes, capture timestamps and source receipts. Current and recovered postgame evidence never changes any pregame bytes.

## Reproducible results at base 64a80bb

| Market | Exact graded spots | Games | Weeks | Hit | Mean break-even | Edge pp | Game-clustered 95% CI pp |
| --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| Receiving yards | 313 | 7 | 11–12 | 52.72% | 53.68% | −0.96 | −12.56 to +8.98 |
| Receptions | 225 | 7 | 11–12 | 44.00% | 54.32% | −10.32 | −22.32 to +2.49 |
| Rushing yards | 112 | 6 | 11–12 | 44.64% | 54.51% | −9.87 | −29.67 to +5.98 |
| Moneyline | 9 | 7 | 11–12 | 66.67% | 66.44% | +0.23 | −19.73 to +16.75 |
| Spread | 10 | 7 | 11–12 | 60.00% | 52.75% | +7.25 | −12.28 to +33.56 |
| Total | 10 | 7 | 11–12 | 40.00% | 52.46% | −12.46 | −37.85 to +7.70 |

No exact passing-yard or carry spot was authenticated. 37 rows still did not reproduce as the identical official final stat and win/loss and are excluded. There are 679 exact graded price spots in total, 650 props, across seven games and **two** weeks. No single market meets the 30 spots/four weeks/+3 percentage points/positive lower CI criteria. Game-level protocol counts are independent of this market audit. Nothing here changes weights, gates, or `projection_ready`.

## Running the audit

`python -m evaluation.readiness` is report-only. Use a repository checkout with the historical immutable packet objects, not just HEAD. A shallow checkout can safely fetch only the lock code revisions below. Missing objects reduce the verified cohort; the report cannot silently substitute newer files.

```bash
git fetch --no-tags --depth=1 origin 6051281f02cace71e36085bec74da69d47126d76 02316aa796743b6caf60fe227b0a04b02268c0f3 79ad60929eb624727f133b8fa035714efd53880a bd6c9de6f9a19c9eeb49eb124ee28bc6fc8e09e5 da0725fb8ec687ba0beb2910a9efecac0cf9c49d 832c5693255e4b481bc1c4bfe12c175fb4173edd d8783fac9d9ebae6f7e87b4d8a3fdb0b81c5b163 aa60efa49fce9f309f2d7ab6559912d9de2b9896
python -m evaluation.readiness
python -m pytest -q evaluation/tests grading/tests
```

For partial clones, materialize the exact historical packet blobs before disconnecting; e.g. `git show <code_commit>:pregame/packets/<game_id>/packet.json >/dev/null`. Never regenerate a past pregame packet.
