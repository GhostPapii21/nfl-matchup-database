# Market scanner and CLV tracker (deliverable 4)

Research only. Recommends; never places a bet. `projection_ready` is untouched.

```sh
python -m data_ingest.odds_history.build   # refresh saved quotes (about 3 min)
python -m market_scanner.today             # bet card for games not yet kicked off -> out/bet_card_<date>.md/.csv
python -m market_scanner.replay            # replay every saved 2026 snapshot, grade flags -> out/replay_*
python3 -m pytest -q market_scanner/tests
```

## How it prices
- Sharp reference: Pinnacle's main pair at the latest snapshot no later than the soft quote (+5 min for the same
  pull) and at most 180 min older. De-vigged three ways (multiplicative, power, Shin); a quote is flagged only if
  EV >= +2% under **all three** (multiplicative alone over-rates longshots).
- Same line: fair probability = Pinnacle no-vig. Moneylines likewise.
- Different spread/total line, at most 1.5 points away: the key-number pmf (`betmath.keynumbers`) is shifted to
  reproduce Pinnacle's no-vig probability, then read at the soft line (push-aware). Wider alt lines are not priced:
  the first replay showed the pmf's tails are too fat (alt spreads 2+ points off won 13% vs 34% predicted).
- Props: same line only. EV > 15% is labelled suspicious (stale or mismatched), not flagged.
- Stake: 0.25 Kelly, capped at 2% of bankroll.

## Replay, 2026 weeks 6-13 (saved snapshots only, walk-forward)
First flag per game x market x book x selection x line; CLV against the last Pinnacle pair saved before kickoff.

| | bets | with a close | CLV (prob pts) | beat close | graded | ROI (95% CI) |
|---|---:|---:|---:|---:|---:|---|
| All flags | 507 | 351 | +1.66 | 83% | 394 | -2.5% (-12.5 to +7.6) |
| Props | 438 | 310 | +1.61 | 83% | 343 | +0.3% (-10.4 to +11.0) |
| Spreads | 56 | 33 | +1.61 | 88% | 42 | -24% (-54 to +6) |
| Moneyline | 9 | 6 | +5.19 | 83% | 6 | too few |
| Totals | 4 | 2 | -0.10 | 50% | 3 | too few |
| Close within 60 min of kickoff | 61 | 61 | +1.68 | 82% | 59 | -4.2% (-33 to +24) |
| Control: quotes NOT flagged (EV -2% to 0) | | 1,820 | -0.81 | 22% | | |

Reading: flagged prices beat the Pinnacle close far more often than unflagged ones, so the scanner is finding soft
prices that lag Pinnacle. Results are consistent with zero and with the +3.6% the CLV implies: 394 graded bets is
well under the ~1,000 needed, and bets on the same game or player are correlated, so the CI is too narrow if anything.
Spread flags that needed key-number repricing lost (44 graded, CI -57% to +1%) and are listed separately on the card
as unvalidated. Most closes are stale (only 61 of 351 within an hour of kickoff).
