# Model audit for MNF CAR @ TB (2026-11-30)

Research only. `projection_ready` stays false; nothing here is merged or promoted.

| file | what |
|---|---|
| `env_backtest.py` / `env_backtest.json` | Leave-one-season-out test (2018, 2020, 2022, 2024-26; 2,558 team-games) of weather (wind 15+, temp 32 or lower), rest (short rest, off bye, rest difference), travel (1,500+ miles, time zones east), and the opponent's season takeaway rate, each added to a market + season-volume baseline. Also how much of an offense's / defense's form persists after the market (regression to the mean). |
| `ceiling_backtest.py` / `ceiling_backtest.json` | Backtest of the ceiling-lean rule in `engines/spatial/edges.py` on the spatial walk-forward rows (765 "moderate" receivers, median 35-70 yds). |
| `../../engines/spatial/edges.py` | Per-game edges report: receptions given targets, team volume vs regressed form, ceiling leans, held-in-check absorption (sim + real games), QB target zones vs defense, QB vs blitz, census. |
| `../../runs/mnf_car_tb_2026-11-30/` | Tonight's runs: sim_v7 100k (mc/bias/gr), spatial sp 100k, DOOE 100k, edges. |

Reproduce:
```
python3 -m engines.sim_v7.cli run --game 2026_12_CAR_TB --n 100000 --out runs/mnf_car_tb_2026-11-30/sim_v7
python3 -m engines.spatial.slate --frozen runs/mnf_car_tb_2026-11-30/sim_v7 --cutoff 2026-11-30 --n 100000 --out runs/mnf_car_tb_2026-11-30/sp
python3 -m engines.spatial.edges --game 2026_12_CAR_TB --frozen runs/mnf_car_tb_2026-11-30/sim_v7 --cutoff 2026-11-30 --n 100000 --out runs/mnf_car_tb_2026-11-30/edges
python3 -m engines.dooe.slate --frozen runs/mnf_car_tb_2026-11-30/sim_v7 --cutoff 2026-11-30 --n 100000 --out runs/mnf_car_tb_2026-11-30/dooe
python3 research/mnf_audit_2026-11-30/env_backtest.py --out research/mnf_audit_2026-11-30/env_backtest.json
python3 research/mnf_audit_2026-11-30/ceiling_backtest.py --rows runs/spatial_wf/rows_rushfix.parquet --out research/mnf_audit_2026-11-30/ceiling_backtest.json
```
Key results are in the PR description.
