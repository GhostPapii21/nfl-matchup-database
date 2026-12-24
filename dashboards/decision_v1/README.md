# GHOST6 Projection & Slip Decision Intelligence V1

A supplementary board. It does not replace Tactical V5 or Rushing V4 and links to both. **Design: waiting for Rico's approval.** ChatGPT rendering is not demonstrated.

| | |
|---|---|
| Source | [engines/intelligence/board.py](../../engines/intelligence/board.py), `render(run_folder)` |
| File in a run | `intelligence/decision_board.html` |
| Data | The run's stage files, embedded unchanged. Pick lists are cut to the shortlist, main lines and eligible picks |
| Needs | A browser. No network, no install |
| Specification | [spec.json](spec.json) |
| Test | `python -m pytest -q engines/intelligence/tests/test_board.py` |

```bash
python -m tools.ghost6_game_bundle fetch  --game-id 2026_16_HOU_PHI
python -m tools.ghost6_game_bundle latest --game-id 2026_16_HOU_PHI
```
