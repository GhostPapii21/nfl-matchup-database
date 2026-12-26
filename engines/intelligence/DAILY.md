# The daily session

What a Claude session does each day on this model. The goal: projections that are right, chances that are honest, and picks that pay after the price. The first money goal is a return of 2 to 3%, then higher. The code does the arithmetic (`brain.py`). The session does the thinking.

## The team

The lead is the session, or `model-coach` when the session hands it the day. The lead gives out the work, checks it, and is the only one that edits or commits. Never run two leads at once. Helpers are in `.claude/agents/`.

| Helper | Job | When |
|---|---|---|
| `model-coach` | Runs this whole page: check, grade, project, improve one thing, report | Any day, or when the owner asks how the model is doing |
| `news-scout` | Beat reports and official news on unsettled players, up to four games each | Before projections are frozen |
| `idea-researcher` | One idea for one named weakness | When the idea list is used up. Up to three at once, each on a different weakness |
| `skeptic` | Tries to break the day's change | Before a change to a forecast or a claim is committed |

Use the fewest that fit the day, often none. More helpers do not make more finished games, and every extra idea tried on the same two seasons raises the odds of a lucky winner. That is why one judge decides and failures stay on record.

## Done means

1. Yesterday's finished games are graded, or the missing data is named.
2. Every game in the next seven days has a frozen projection, or the reason it does not is named.
3. One question from the report was worked on, and it ended ACCEPTED, REJECTED or BLOCKED.
4. The tests pass, the work is committed, and the owner has a short summary.

Stop after one question. Do not retry an idea that failed unless its data changed.

## Steps

0. **Check.** `python -m engines.intelligence.checkup` names what is broken, what is due and the next job. Fix a FAIL first. `engines/intelligence/mistakes.json` lists what already went wrong and the test that guards it. Run it again with `--tests` before you commit.
1. **Data.** Are finished games missing from the pinned files in `engines/current_inputs.json`? Fetch the new nflverse files, keep them under a new dated name, compare game and row counts with the old pin, then `python -m tools.build_input_manifest pin`, but only once every game of that week is in the file. Pinning after a Thursday game makes the other engines refuse to run; archive the file and leave the pin alone. Each file needs its `.provenance.json`. Never overwrite a raw file.
2. **Grade and project.** On game days do this again in the two hours before each kickoff, because only those prices count toward proof. `python -m engines.intelligence.line_results update --write`, then `python -m engines.intelligence.brain run --write --ideas 1`.
3. **Read** `research/learning_state/brain/REPORT.md` and answer in plain words: Is it accurate? Is it profitable? Which misses were bad luck and which were wrong reads? What was missing?
   Then ask **why** for each finished game. `python -m engines.intelligence.situations GAME --plays FILE` prints what each team chose by quarter, who carried and who was thrown to. Compare it with what we said, and write one entry in `situations.json` for each read that failed: what we read, what happened, why, a question that can be tested, and the kind of game it was. The next run tests it on every past game and lists the coming games that fit. Before a breakdown, read "Why were our reads wrong" and "Questions it asks its own projections" in the report and say which lessons apply. A lesson marked DOUBTED or NOT PROVEN is not used as a reason for a pick.
   **Breakouts:** name candidates from the types we read well. The report's type table says which those are. For a weak type use the middle projection and the lowered chance, not a breakout call (owner's rule, 26 December).
4. **Who is playing.** `brain.py` reads ESPN rosters, depth charts and injuries, NFL.com, CBS and Sleeper on every run (`availability.py`). Settle what it leaves open with beat reports: save them in `research/learning_state/availability/reports.json` with a link and the report's own time, then run the projections again. Injured reserve and inactives always beat a depth chart. A quarterback the team has named goes in with status `Starter`. A pick is VALUE only on a price from the last two hours that is newer than the news. EARLY is a watch list and WAIT is unsettled.
5. **Improve one thing.** Take the largest repeating miss. Write one new entry in `ideas.json`, or a new group of inputs in `learner.py` with a test that it uses nothing from the game itself. `judge()` decides. Never loosen it, and never edit it in the same change as an idea.
6. **Record** the result in `HYPOTHESES.md`, failures too. A new champion also goes in `MODEL_LOG.md`. A mistake of our own goes in `mistakes.json` with the test that would have caught it.

## Rules from the week 16 misses (`research/miss_review/`)

- **Breakouts:** name the model's top three by chance in each game, and anyone in the report's "The line jumped" table. Anything else is marked as opinion. Ours went 2 for 10 while the model's top three went 5 for 12.
- **No hand changes to a locked number.** On the Packers and Bears they landed closer 10 times and farther 9. A news report about roles is shown beside the number; it does not remove it.
- **An under on a player whose line jumped needs its own reason.** The book has priced a bigger role.
- **Wrong chances are half of a yards miss,** and mostly the player's share, not the team's total. Say the role question first.

## Boosts and mixed tickets

The owner bets FanDuel tickets that mix sides, totals, halves, quarters and props, often with a 30% or 50% profit boost. `rico_slips/boost.py` gives the hit rate a boosted ticket needs, and `cheap_legs()` ranks game, half and quarter legs by how close FanDuel is to Pinnacle. Use the price the book shows for a same-game parlay. Ask for the boost's own terms: top stake, lowest odds, number of legs.

## Learn from the owner's slips

When the owner sends slips, type each leg into a new `rico_slips/data/slips_<date>.csv` (no stakes, returns or bet ids: the repository is public) and run `python -m rico_slips.coach after`. It says which losing legs were bad picks and which were bad luck, from pregame facts only. Before suggesting or reviewing a ticket run `python -m rico_slips.coach before FILE`. STOP means a leg we would not take. FIX means too many legs, a repeated player or a wasted boost. OK means no known mistake, not a good bet.

## Honest limits

- 2026 weeks 4 to 15 were looked at many times while this was built. The clean score is the frozen projections in `research/learning_state/brain/frozen/`, from week 16 on.
- Profit is claimed only when the contract in `brain.py` is met on frozen projections.
- No bets are placed. No paywall or login is bypassed. Data comes from open or licensed sources.
- The network, a paid credit or a merge can block a step. Say so; do not work around it.
