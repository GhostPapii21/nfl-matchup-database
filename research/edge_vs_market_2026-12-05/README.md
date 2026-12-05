# Edge vs FanDuel receiving lines: timing, no-vig, market anchor, targets (2026-12-05)

Research only. Nothing here changes the board, `projection_ready` or engine defaults. Weeks 13-16 (lockbox) are never loaded.

Rico's question: the staged backtest (median, volume-first, role change, game environment, signals agree) sat at
47-57% on ~540 FanDuel lines and nothing cleared 52.4% with confidence. What is missing?

## Data
- **FanDuel main lines with an early and a closing snapshot**: `pregame/direct_lines` git history, weeks 10-12
  (`build_snapshots.py`). 834 player-markets (418 rec yds, 416 receptions) across 30 games. Median early snapshot was
  **83 h before kickoff**, median close 2.5 h. 794 settle against the 2026 pbp (players who did not play are voided).
- Dev = weeks 10-11 (14 games, 365 lines). Held-out = week 12 (16 games, 429 lines).
- **Volume-first model ("vf")** (`features.py`): targets ~ NegBin (k=13.1, fit on 2025), catches ~ Binomial(shrunk catch
  rate), yards = sum of shifted-Gamma per-catch yards. Zero-target and zero-catch games come out of the simulation. Only
  weeks before the game feed it.
- **Engines** (sim_v7 `p_mc`, W_vol/X_script `p_eq`, spatial `p_sp`) from `research/book_test_2026-12-02/scored_props.csv`,
  used only where their line equals the FanDuel snapshot's line.
- CIs are 90% game-cluster bootstraps. ROI is at FanDuel's actual prices.

## Results (`analyze.py` → `results.json`)

**0. Market moves carry the information.** Receptions: the close is sharper than the early line (Brier .2393 vs .2446).
Rec yds lines moved in 63% of cases (receptions mostly moved price). Siding with the later move at the early line would
have hit 60% (yds) and 66% (receptions). That is hindsight, but it shows what CLV measures.

**1. Closing line value: the model has real information, but the market prices it in before kickoff.**

| vf model, edge ≥ 8 pts vs no-vig | Bets | Hit | ROI | CLV (pts of prob) |
|---|---|---|---|---|
| Rec yds at the **early** line | 149 | 53.0% | −0.2% [−12, +13] | **+1.3 [+0.4, +2.1]** |
| Rec yds at the **close** | 154 | 48.1% | −9.3% [−22, +2] | – |
| Receptions at the **early** line | 205 | 49.3% | −5.8% [−17, +8] | **+1.5 [+0.6, +2.3]** |
| Receptions at the **close** | 197 | 42.1% | **−22.3% [−34, −10]** | – |

- CLV is positive at every threshold (0 to 12 pts) in both markets, and the CI excludes 0 on the held-out week alone.
- The same model bet at the close loses, significantly so for receptions. By kickoff, what is left of the disagreement
  is mostly model error.
- +1 to +2 pts of CLV is smaller than FanDuel's hold (about 4-5 pts per side), so it does not cover the juice yet.
- sim_v7/W_vol/spatial show near-zero CLV on yards and +0.5 to +1.4 on receptions.

**2. Probability vs no-vig with a threshold chosen on dev.** Dev picked 8 pts for both markets. Held-out week 12:
rec yds 82 bets, 56.1% [46, 67], ROI +5.8% [−14, +26], CLV +1.7 [+0.2, +2.9]. Receptions 111 bets, 48.6%, ROI −6.1%
[−26, +14], CLV +1.6 [+0.2, +3.0]. **Not an edge.** The sample is too small to tell +5% from 0.

**3. Market-anchored beats from-scratch, but only just beats the book.** Fit on dev: logit P = logit(FanDuel no-vig) + features.
Held-out log loss vs FanDuel (negative = better):

| | From scratch (vf) | Anchored on the line |
|---|---|---|
| Rec yds, close | +.027 [+.002, +.050] (worse) | **−.0075 [−.013, −.001]** |
| Receptions, close | +.067 [+.026, +.103] (worse) | −.0056 [−.012, +.000] |

- The fitted weights explain why: the model-vs-book disagreement gets weight ≈ 0 (−0.04 to −0.12). The median gap gets a
  small positive weight. **Recent target trend gets a negative weight (−0.15 to −0.23) in all four fits**: the market
  over-reacts to a 2-3 week target spike.
- Anchored 3-pt bets on held-out: yds 45 bets 55.6% (+4.4%); receptions 44 bets 63.6% (+10%, CI −10 to +34).

**4. Targets: the line knows volume better than we do.** Market-implied mean receptions (from line + no-vig) vs the model,
396 receptions props:
- Receptions MAE: model 1.55, market 1.44 (diff CI +0.06 to +0.17).
- Targets MAE: model 2.02, market-implied 1.92 (CI +0.02 to +0.18).
- Regressing (actual − market) on (model − market): slope −0.14 [−0.39, +0.10] for receptions, +0.03 for targets.
  Our volume disagreement has no information the line does not already have.

That is the core answer. Every layer we add is built from the same public stats FanDuel already uses. On volume, the
part that matters most, the book is ahead of us. Layers on top can't fix that.

## Leads to track live (not proven: about 80 cells were looked at, so some will be chance)
- Yards median gap ≥ 15 at the early line: 51 bets, 72.5% (overs 71%, unders 75%). Many unders are depth WRs with a
  median of 0 against lines of 15.5-20.5. At ±10 it is only 53%, so it is not monotone.
- Fade target spikes: last-3 targets ≥ 1.5 above season → under hit 62% in both markets (n=34).
- W_vol (`p_eq`) yards edge ≥ 8 pts at the close: 60 bets, 63%, ROI +20% [+2, +35]. The earlier all-books test (`research/book_test_2026-12-02`)
  did not clear 0 for W_vol.

## What to change
1. **Bet early, grade by CLV.** Props are up ~83 h before kickoff. Take model leans on the Thursday/Friday line. Stop
   acting on model-vs-line gaps in the last hours: that is where the model loses. Log the early and closing price of every
   lean and report average CLV each week. It settles in weeks, while hit rate needs a season.
2. **Anchor on the line.** Start from FanDuel's no-vig probability. Let only a few features shift it: median gap, target
   trend (fade), and news. Stop rebuilding the line from scratch.
3. **The missing input is news, not math.** The line beats us on volume. Our only realistic volume edge is knowing
   about inactives or a role change before FanDuel moves. That means the post-inactives re-run (~90 min before
   kickoff), and comparing against the snapshot just before the news.
4. **Get more lines.** n per strategy needed at −110: 2-pt edge ≈ 1,700 bets, 3-pt ≈ 750, 5-pt ≈ 270. We have
   30 games with open/close history. Keep the snapshot workflow running every week. A paid historical props archive
   (2023-25) would get to that size; otherwise it takes most of a season.

## Reproduce
```
git fetch --shallow-since=2026-10-20 origin main
pip install pyarrow scipy
python3 research/edge_vs_market_2026-12-05/build_snapshots.py   # snapshots.csv
python3 research/edge_vs_market_2026-12-05/features.py          # rows.csv (~10 s)
python3 research/edge_vs_market_2026-12-05/analyze.py           # results.json (~3 min, bootstraps)
```
