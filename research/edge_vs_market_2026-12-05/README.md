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

## Follow-up 2026-12-12: the same tests on 2024-25 (9,569 graded FanDuel lines)
The repo already holds FanDuel receiving yards and receptions lines for 2024 (270 games) and 2025 (266 games), saved
from The Odds API about 14 minutes before kickoff (`data/historical/odds_canonical/blitz_v2/raw_oddsapi`). That is
12x the 2026 sample. These are closing lines only, so no CLV here. `hist_build.py` → `hist_rows.csv`,
`hist_analyze.py` → `hist_results.json`. Dev = 2024 (4,779 lines, 238 games), held-out = 2025 (4,790 lines, 234 games).
The model is the same volume-first model, fed only season-to-date games before each week.

| Test (held-out 2025 unless noted) | Result | Verdict |
|---|---|---|
| From-scratch model vs FanDuel, log loss | worse by +.040 (yds) and +.057 (rec), CIs exclude 0, both seasons | book wins |
| No-vig threshold bets (threshold chosen on 2024) | yds 3 pts: 1,895 bets 49.3%, ROI −6.6% [−10, −3]; rec 12 pts: 833 bets 49.6%, ROI −7.5% [−13, −2] | loses, CI below 0 |
| Every threshold 3-16 pts, both markets, both seasons | ROI −3% to −10% | no threshold works |
| Line-anchored model, log loss vs FanDuel | yds −.0016 [−.0028, −.0005]; rec −.0001 [−.002, +.002] | tiny gain on yards only |
| Anchored yards bets, edge ≥ 2 pts | 463 bets (401 unders), 55.7% [51.7, 59.6], ROI +5.5% [−1.5, +13] | best result, CI crosses 0 |
| Anchored receptions bets ≥ 4 pts | 419 bets 46.3%, ROI −12.9% [−20, −6] | loses |
| Targets: model vs line-implied MAE | targets 2.11 vs 1.98; receptions 1.62 vs 1.53 (CIs exclude 0, both seasons) | line knows volume better |
| (actual − line) on (model − line) | slope −0.13 [−0.24, −0.01] rec; −0.04 targets | our disagreement is noise or worse |
| Blanket unders | unders hit 52-55%, but FanDuel prices them at −110 to −120: ROI −1.6% to +1.9%, CIs cross 0 | priced in |

**The leads from the 2026 sample, checked on 2024-25:**
- **Yards median gap ≥ 15: dead.** 2024 overs 42.4% (ROI −19%), 2025 overs 44.9% (−15%), both CIs below 0. Unders
  were break-even. The 72% on 51 bets in 2026 was luck.
- **Fade a target spike (last 3 games ≥ 1.5 targets above the season average) → under: mixed.** 2025 yards unders
  59.5% n=215, ROI +12.7% [+3, +22]; ≥ 2.5 above: 62.9% n=70. But 2024 was 53.0% (+1%) for yards and 49.2% (−8%) for
  receptions. It failed in the dev season, so it is not proven. Track it live; do not bet it yet.
- **W_vol at 8+ pts:** can't be tested here (no engine rows for 2024-25).

**What the bigger sample settles:** the 2026 conclusions hold with 12x the data. A model rebuilt from public stats
loses to FanDuel's closing line, and no threshold fixes it. The line predicts targets better than we do. Starting
from the line and nudging it is the only version that doesn't lose, and its best case (+5.5% on yards bets, 87% of them
unders) is not proven. The edge is not in the closing-line math. It has to come from earlier lines (CLV, which
we can only measure on 2026 snapshots) or from news FanDuel hasn't priced yet.

## Follow-up 2026-12-12 (2): injury and inactive check before betting
Rico's point: an early bet only holds if the player's role holds to Sunday, so the injury read comes first.
`injury_build.py` joins the nflverse injury reports (final game status, final practice status, injury type) and
season-to-date baselines (targets, target share, snap share) to the 2024-25 FanDuel lines; `injury_analyze.py` →
`injury_results.json`; `injury_2026_check.py` repeats it on 2026 weeks 10-12. Closing lines (~14 min before kickoff),
CIs are 90% game-cluster bootstraps. Limitation: nflverse keeps one report per player-week, so the Wed-Thu-Fri trend
is reduced to the last practice status.

**1. Will he play?** WR/TE/RB, 2024-25 (all listings, not only props):
| Status (final practice) | n | Played |
|---|---|---|
| Questionable, full practice | 173 | 65% |
| Questionable, limited | 406 | 61% |
| Questionable, DNP | 100 | 48% |
| Questionable, hamstring (any practice) | 73 | 48% |
| Doubtful (any) | 90 | 0% |
Props on players who don't play are voided, so the betting question is workload when they do.

**2. Questionable and played (450 props, 230 player-games):** snap share −4.3 pts vs his baseline [−6.2, −2.3],
targets 95% of baseline [89%, 101%]. Q with a full or DNP final practice: targets ~85% of baseline. FanDuel already
shades these lines (line = 0.89x our baseline projection vs 0.94x for unlisted players). Unders +1.3% ROI [−9, +11]:
**priced in, no edge.** Their overs lose (receptions −18% [−29, −7]). The 2026 data agrees: the line drops 2 pts of
probability toward the under between the early line and the close for Q players. FanDuel reacts to the Q tag.

**3. Practice report only, no game designation (on Wed-Fri report, cleared for Sunday): the one gap FanDuel leaves.**
| Sample | Props | Unders hit | Under ROI |
|---|---|---|---|
| 2024 | 908 | 52.9% | −0.9% |
| 2025 | 892 | 59.6% | +11.4% |
| 2024-25 pooled | 1,800 | 56.2% | **+5.2% [+0.4, +9.9]** |
| 2026 wk10-12 | 161 | 57.8% | +5.7% |
- Unlisted players: unders 50-52%, ROI −3% to −6%.
- FanDuel does not move these lines: 2026 early-to-close move +0.25 pts (toward the over). The market treats "full
  practice by Friday" as healthy. These players' yards came in at 0.83x baseline while the line sat at 0.92x.
- By injury: hamstring (127 props) unders 67% in 2024 and 71% in 2025 (ROI +26%, +33%); ankle (202) 64% and 60%
  (+22%, +14%). These are subgroups picked after looking at about 10 injury types, and 2026 has only 26 such props
  (42%). Treat them as the strongest candidates, not proven.

**4. A key WR/TE (≥ 20% target share) out or doubtful:** teammates' targets rise 34% [24%, 45%] (WR +43%, TE +40%,
RB +13%), snaps +7 pts. FanDuel raises their lines to 1.10x baseline. Actual came in at 1.20x, so it under-adjusts a
little. Overs: WR teammates 50% (ROI −5%, priced), **TE teammates 58.8% n=102, ROI +11% [−8, +31]** (not proven).

**What this means for the early-bet workflow**
- Fold the report in before any lean: Doubtful = skip; Questionable = skip overs, workload ~95% of targets and −4 pts
  snaps; a teammate WR1/TE1 out = +34% targets for the rest, mostly priced for WRs but not fully for TEs.
- The tested gap is the player who was on the practice report and then cleared. FanDuel prices him as fully healthy.
  It needs the Friday report, so the bet goes in Friday or Saturday, not Tuesday. Track it as a challenger (pooled
  +5.2%, CI above 0 on 1,800 bets, one flat season).

## What to change
1. **Bet early, grade by CLV.** Props are up ~83 h before kickoff. Take leans on the Thursday/Friday line. Stop
   acting on model-vs-line gaps near kickoff: 2024-25 shows that loses 6-10% at every threshold. Log the early and
   closing price of every lean and report average CLV each week (`market_scanner` on PR #214 has the tracker).
2. **Anchor on the line.** Start from FanDuel's no-vig probability. Drop the median-gap rule (dead on 2024-25).
   Keep the target-spike fade as a tracked challenger only.
3. **The missing input is news, not math.** Our only realistic volume edge is knowing about inactives or a role
   change before FanDuel moves: the post-inactives re-run (~90 min before kickoff), compared against the snapshot
   just before the news.
4. **Sample size.** 2024-25 gives ~4,800 lines per season at the close, enough to prove or kill a 3-pt edge. For
   early-line CLV we still only have 2026 (snapshots from week 10). The 3-hourly snapshot workflow on main keeps adding to it.

## Reproduce
```
git fetch --shallow-since=2026-10-20 origin main
pip install pyarrow scipy pandas
python3 research/edge_vs_market_2026-12-05/build_snapshots.py   # snapshots.csv
python3 research/edge_vs_market_2026-12-05/features.py          # rows.csv (~10 s)
python3 research/edge_vs_market_2026-12-05/analyze.py           # results.json (~3 min, bootstraps)
python3 research/edge_vs_market_2026-12-05/hist_build.py        # hist_rows.csv, 2024-25 (~1 min)
python3 research/edge_vs_market_2026-12-05/hist_analyze.py      # hist_results.json (~15 s)
python3 research/edge_vs_market_2026-12-05/injury_build.py      # injury_rows.csv
python3 research/edge_vs_market_2026-12-05/injury_analyze.py    # injury_results.json
python3 research/edge_vs_market_2026-12-05/injury_2026_check.py <injuries_2026.parquet from nflverse releases>
```
