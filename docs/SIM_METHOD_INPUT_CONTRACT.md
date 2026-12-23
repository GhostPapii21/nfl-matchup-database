# SIM V7 inputs: what each method hears

Research only. `projection_ready` stays false everywhere.

| Input | Monte Carlo and Bias | Game Randomness (GR) |
|---|---|---|
| Market spread and total | Sets each team's scoring rates | Changes how often each real drive is picked, so simulated points land near the implied points |
| Coverage | Target-share multiplier | The same multiplier. It moves targets between modeled players and cannot add any |
| Board opportunity | Blended target and carry shares (weight 0.50) | The same blend, applied to GR's own replayed shares |
| Opponent pressure and rush allowance | Efficiency and volume factors | Existing drive weights and yardage factor (unchanged) |

GR replays real drives. `engines/sim_v7/gr_board_inputs.py` changes only the drive weights (maximum entropy with a ridge),
so points stay tied to yards and catches stay within targets. With none of the three inputs present the draws match the old
GR exactly. `SIMV7_GR_BOARD_INPUTS=0` restores engine 7.3.2.

These limits are engineering guards, not fitted values: drive points may move by 0.5x to 2x, ridge 0.02, and at least 50% of
GR's effective drive sample is kept. No accuracy gain has been measured. The calibration fit (`calibration.py`) still
scores GR without board inputs, because historical boards were not archived for it.

## Inputs and refusals

- `engines/current_inputs.json` is the one list of current files. Move a pin with
  `python3 -m tools.build_input_manifest pin --name pbp_2026 --path <archived file>`. A pin cannot go backwards.
- Every `cli run` needs `--input-manifest`. Build it with `python3 -m tools.build_input_manifest game --game <id> --as-of
  <time with offset> --out DIR` (or `slate`). It binds the game, forecast time, board, weeks and hashes.
- A missing, changed, too-old or too-new input refuses with a code. Refused games leave `<game>.refusal.json`.
- Each week needs the previous week's play-by-play archived and pinned. Week 17 refuses until Week 16 is pinned.
- Tests and research on finished weeks pass `replay=WEEK12_REPLAY` or their own `ReplayInputs`. Protected runs refuse those.
- NGS and Sharp coverage may lag. The manifest marks them `STALE` with the last week or pull time.

## Market source

`engines/market_contract.py` uses Pinnacle, then FanDuel, DraftKings and BetMGM. Spread and total come from the same book.
Quotes need a timestamp before the forecast and kickoff.

| `source_status` | Meaning | `research_only` |
|---|---|---|
| `APPROVED_BOOK` | Named book, 24 hours old or less | false |
| `APPROVED_BOOK_STALE` | Named book, older than 24 hours | true |
| `SCHEDULE_CONSENSUS_FALLBACK` | nflverse schedule line, no book and no quote time | true |
| `MISSING` | No usable line. GR gets no market input; Monte Carlo uses its older team-average estimate | true |

A degraded source is labeled. The simulated ranges are not widened, because no tested widening factor exists.

## Personnel receipts

`<game>.personnel_receipts.json` says what is known for each team. Only a dated official inactive list with positions counts
as `CONFIRMED` and removes players. The free-text parser has listed available players as inactive, so its rows are
`UNVERIFIED_PARSE` and remove nobody. A listed quarterback is `LISTED_NOT_ANNOUNCED` until an official source names him.
A quarterback who cannot be resolved still refuses the game.
