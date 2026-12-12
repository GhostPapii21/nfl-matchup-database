# Combined card: scanner finds the price, our models pick the side

Research only; recommends, never places a bet. Built on the market scanner (`market_scanner/`, PR #214) without
changing it.

```sh
git fetch origin main && git merge origin/main        # fresh direct-lines snapshots
python -m data_ingest.odds_history.build              # ~1-3 min
F=/mnt/project-files
python -m combined_card.build \
  --feed-dir $F/parlay-reads-2026-12-05/sunday_w13/engine_feed \
  --rbg $F/rb-audit-2026-12-05/week13/rbg_week13_pre_inactives.csv \
  --matchup $F/archetype-matchup-2026-12-05/sunday_w13/reads_matchup.csv
python -m combined_card.backtest_agreement            # agreement backtest -> out/agreement_backtest.json
python -m pytest -q combined_card/tests
```

Point `--feed-dir` / `--rbg` at the post-inactives engine runs when they exist.

## What each row says
- **Best price**: the scanner flag (EV >= +2% vs de-vigged Pinnacle under multiplicative, power and Shin), and the
  best price for the same pick at any book.
- **FanDuel**: every FanDuel main line for the pick. A FanDuel line a half point off Pinnacle's is re-priced by
  shifting Pinnacle's fair chance by the model's probability between the two lines ("est.").
- **Model**: chance the flagged side wins from sim_v7 MC + spatial (the blend graded best in the parlay-reads
  backtest). RB-G (RB workload model) is shown beside rushing picks. "engines split" = MC and spatial differ by 15+ pts.
- **Read**: AGREE if the blend gives the side 53%+, DISAGREE at 47% or less, else NO READ.
- **Context**: parlay action read (STEP UP / AGREE / FADE) and receiver-type-vs-defense call, as published.

Sections: model agrees, price only (no read), skip (model disagrees), and unvalidated spread re-prices.

## Does agreement help? (`backtest_agreement.py`)
100 graded scanner flags, rec/rush yards, 2026 wk8/11/12 (the weeks with both a saved Pinnacle pair and a walk-forward
engine read). Receptions flags have no saved past engine read, so they are not in it.

| Read | Bets | Games | Won | ROI (95% CI) | Model side % | Pinnacle fair % |
|---|---:|---:|---:|---|---:|---:|
| AGREE | 49 | 17 | 53% | +0.5% (-26% to +27%) | 61% | 55% |
| DISAGREE | 25 | 12 | 40% | -25% (-62% to +13%) | 39% | 55% |
| NO READ | 26 | 15 | 62% | +17% (-20% to +53%) | 49% | 54% |

Agree minus disagree ROI +23 pts, game-cluster bootstrap CI -52 to +93. Nothing is proven at this sample. The
model is far more confident than the market (61% vs 55% on AGREE) and that extra confidence did not pay, so: use
DISAGREE as a reason to skip, do not size up on AGREE, and keep grading every week (CLV and results) until each
group has a few hundred bets.
