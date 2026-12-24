# The daily session

What a Claude session does each day on this model. The goal: projections that are right, chances that are honest, and picks that pay after the price. The code does the arithmetic (`brain.py`). The session does the thinking.

## Done means

1. Yesterday's finished games are graded, or the missing data is named.
2. Every game in the next seven days has a frozen projection, or the reason it does not is named.
3. One question from the report was worked on, and it ended ACCEPTED, REJECTED or BLOCKED.
4. The tests pass, the work is committed, and the owner has a short summary.

Stop after one question. Do not retry an idea that failed unless its data changed.

## Steps

1. **Data.** Are finished games missing from the pinned files in `engines/current_inputs.json`? Fetch the new nflverse files, keep them under a new dated name, compare game and row counts with the old pin, then `python -m tools.build_input_manifest pin`. Never overwrite a raw file.
2. **Grade and project.** `python -m engines.intelligence.line_results update --write`, then `python -m engines.intelligence.brain run --write --ideas 1`.
3. **Read** `research/learning_state/brain/REPORT.md` and answer in plain words: Is it accurate? Is it profitable? Which misses were bad luck and which were wrong reads? What was missing?
4. **Check the coming games** by eye against dated news: quarterback, who is out, the notes under "Coming games". A pick that depends on a wrong starter is wrong.
5. **Improve one thing.** Take the largest repeating miss. Write one new entry in `ideas.json`, or a new group of inputs in `learner.py` with a test that it uses nothing from the game itself. `judge()` decides. Never loosen it, and never edit it in the same change as an idea.
6. **Record** the result in `HYPOTHESES.md`, failures too. A new champion also goes in `MODEL_LOG.md`.

## Honest limits

- 2026 weeks 4 to 15 were looked at many times while this was built. The clean score is the frozen projections in `research/learning_state/brain/frozen/`, from week 16 on.
- Profit is claimed only when the contract in `brain.py` is met on frozen projections.
- No bets are placed. No paywall or login is bypassed. Data comes from open or licensed sources.
- The network, a paid credit or a merge can block a step. Say so; do not work around it.
