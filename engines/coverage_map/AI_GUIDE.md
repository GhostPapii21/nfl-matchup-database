# Using the coverage map as an AI

1. Build once: `python -m engines.coverage_map.build --week <W> [--also <game_id>] --out runs/coverage_map/index.html`.
   It already loads today's depth charts and drops anyone out, doubtful or off the active roster.
2. Read `runs/coverage_map/briefs/<game_id>.md`: the same numbers the map draws, both defenses.
3. Check current injury and depth-chart news. If the chart is wrong or late, write the change in a plug file. Do not guess a name.
4. Add your reads to the plug file and build again with `--plug`. Each read needs a `why` that cites the brief.
5. Publish the page to the same link as before.

## Quarterback, routes, coverage

The brief has them for every game, both ways, plus a table that labels each layer. Read them together: where the QB has thrown in
his last seven games, whether this defense is soft there, which receiver runs routes to that spot, and who is likely near him.

- Say "estimated" when you name a defender. It is a likelihood, not an assignment, and the top name is right about one time in four.
- Give the season the routes come from. No routes means none were charted (rookies), not that he runs none.
- If the brief notes that the schedule and the lineup name different quarterbacks, check the news and fix it with a plug file.
- Read "Role changes and questionable players" first. A drop in snaps next to an injury line is an injury, not a demotion.
- "Weak" defenders are the worst quarter over seven games. It carries over a little for corners and linebackers and is not proven for
  safeties, so do not sell it as a prediction. Do not add PFF numbers: its terms do not allow it.
- "Who produced against" lists the opponent's top producers in games a weak defender played. Do not write that he allowed those yards
  to them. "Likely to draw" players did not beat their own average in testing: offer them as matchups to look at, not as picks.
- If a layer says Missing, say so. Do not fill it in from memory.

## Plug file

    {
      "as_of": "2026-12-21 18:50 ET",
      "source": "official inactives",
      "teams": {
        "KC": {"out": ["Josh Downs"], "defense": {"NB": "Kristian Fulton"}, "offense": {"SLOT": "Rashee Rice"}}
      },
      "reads": [
        {"defense": "NE", "offense": "KC",
         "breakout": {"player": "Rashee Rice", "why": "NE is 30th in yards per target to the slot."},
         "edge": {"player": "Travis Kelce", "why": "..."},
         "note": "optional line about the whole matchup"}
      ]
    }

- Every part is optional. Lineup changes need `as_of` and `source`.
- `out` removes a player and the next one on the chart moves up. Naming a player in a spot also brings that player back if listed out.
- Offense spots: X, Z (outside), SLOT, TE1 to TE3, RB1, RB2, FB, QB. Defense spots: the team's own chart, such as LCB, RCB, NB, FS, SS,
  WLB, MLB (4-3) or LILB, RILB (3-4). The build prints the valid list if a spot is wrong.
- The build stops on a name that is not on that team, a player in two spots, or a read on someone who is not in the lineup.
- AI reads show in green with the numbers' own pick printed under them, so a disagreement stays visible.

## Reading it honestly

The breakout pick beat other regulars in the 2024 to 2026 check by a few points and needs fresh weeks. The edge pick did not beat
them. A matchup percentage is not a projection, and neither pick was tested against book prices. Say so when you use them.

## Finished games

Use the page's "Finished" games, or `data/historical/coverage_map/<season>.json`, when reviewing a game: compare each zone with
`exp` (what earlier weeks led us to expect), then read `findings`, each of which names its source. They describe that game. Only a
zone leak has been shown to repeat, by about 2 yards, and the season average already includes it. Do not sell the others as an edge.
