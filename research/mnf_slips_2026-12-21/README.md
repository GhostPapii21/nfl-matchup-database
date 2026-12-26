# MNF NE@KC slips (Claude) + review of Grok's slip generator, 2026-12-21

- `SLIPS_FROZEN_v1_20261221T1512Z.md`: the frozen slips (timestamp in the file and in this commit). `SLIPS.md` = latest version (a v2 is only made if a leg's player is ruled inactive).
- `GROK_GENERATOR_REVIEW.md`: review of PR 357 + the 5 learning docs + heatmap, checked against `learning/sources/empirical_pairs.json` and `rico_slips/out/HISTORY.md`.
- `slips.json`: every leg (FanDuel price, fair after rung tax, our chance, reason) and slip (joint chance, 95% range, lift).
- `pairs_generator_check.csv`: every leg pair through PR 357's `validate_pod_pair` (54 of 55 rejected) with sim joint/lift.
- Grade: `python -m rico_slips.grade_model_slips --csv rico_slips/data/model_slips_2026-12-21_NE_KC.csv --date 20261221 --refresh`. Append Grok / ChatGPT legs to that CSV (model column) to score all three.

Rebuild (research only):
```
pip install pyarrow
git worktree add /home/user/pods origin/research/correlated-2leg-pods-20261221
python -m engines.spatial.weather_week --season 2026 --week 15 --out /tmp/mnf/weather_w15.json
python research/mnf_slips_2026-12-21/scripts/run_sim.py 2026_15_NE_KC 4000 /tmp/mnf/sim.pkl /tmp/mnf/weather_w15.json   # ~20 s
PODS_DIR=/home/user/pods python research/mnf_slips_2026-12-21/scripts/build_slips.py /tmp/mnf/sim.pkl <direct_lines json> /tmp/mnf/out
python research/mnf_slips_2026-12-21/scripts/render.py /tmp/mnf/out/slips.json /tmp/mnf/out "<label>"
```
Method: leg chance = FanDuel ladder price x rung-tax ratio (FanDuel two-way no-vig main line / its alt rung at that line), moved by a stated read. Joint = rank copula on 4,000 paired play-by-play sim trials (sim decides dependence only). The sim gives Walker 12 carries vs 19-20 real, which is why it never sets the marginals.
