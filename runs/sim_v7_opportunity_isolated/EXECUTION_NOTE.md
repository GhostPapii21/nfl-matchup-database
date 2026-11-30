# SIM V7.2 opportunity isolated execution evidence

Date: 2026-11-28
Branch: claude/sim-v7-three-method-engine-20261128

## Executed
`python -m pytest -q engines/sim_v7/tests/test_opportunity.py` against an isolated local
copy of the current GitHub `opportunity.py` and current `test_opportunity.py`.

Data dependency was stubbed minimally as `NV = {}` because full private
repository and nflverse datasets are unavailable in the local container.
Test output:

```
....                                                                     [100%]
4 passed in 0.06s
```

These are genuine isolated module tests, **not** the full repository pytest run.
The two revised module files were inspected on GitHub before execution.
Attempted `git ls-remote https://github.com/GhostPapii21/nfl-matchup-database.git HEAD`:
`fatal: ... Could not resolve host: github.com` (exit 128).

## Unexecuted gates
- `python -m pytest -q engines/sim_v7/tests sunday/tests` in actual repository
- Deterministic smoke in actual repository
- NO-CIN `SUNDAY_SIM_V7_N=2000 python -m sunday game ...` and manifest PASS
- Updated V7.2 opportunity-adjusted 100000x12 NO-CIN accepted trials
- All 10 Sunday games V7.2 run and fresh opportunity-adjusted chronological holdout
- Render and Vercel execution (no pre-existing shell-capable checkout/approved job)

Engine and test files are on PR #168. Do not promote projection_ready or
inherit prior V7.1 12-million-trial certification.
