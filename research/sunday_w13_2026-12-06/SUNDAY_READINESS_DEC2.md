# Week 13 Sunday evidence and relock

Research only. Not a game-day active list, not a weighted scenario, not a release gate.
`projection_ready=false`. Original forecasts and source snapshots stay unchanged.

## Official schedule, Dec 6 (all ET)

[Official NFL schedule](https://www.nfl.com/schedules/2026/by-week/week-13):
* 1:00: DET–ATL, JAX–CHI, CIN–CLE, GB–NO, SF–NYG, LAC–TB, WAS–TEN.
* 4:05: PHI–ARI, MIA–DEN.
* 4:25: CAR–MIN, BUF–NE.
* 8:20: HOU–PIT.

The Thursday KC–LA and Monday DAL–SEA games are not in the 12-game Sunday set.

## Starter evidence and case interpretation

* BUF–NE: [Buffalo depth chart](https://www.buffalobills.com/team/depth-chart) lists Josh Allen first; [Vrabel's starter statement](https://www.nfl.com/news/why-the-patriots-aren-t-pursuing-daniel-jones-tommy-devito-s-our-starter) supports Tommy DeVito despite the club's unofficial depth list still showing the injured Drake Maye first.
* SF–NYG: [official NYG chart](https://www.giants.com/team/depth-chart) lists J.J. McCarthy. [Dec 2 NFL reporting quoting Kyle Shanahan](https://www.nfl.com/news/nfl-news-roundup-latest-league-updates-from-wednesday-dec-2) records expected limited practices for both Brock Purdy and Mac Jones (ankles). Purdy branch requires his clearance; Jones branch requires Purdy unavailable **and Jones himself cleared**. Should both be unavailable, there is no verified modeled fallback. Do not assign probabilities.
* PHI–ARI: [official PHI chart](https://www.philadelphiaeagles.com/team/depth-chart) lists Joe Milton. [Cardinals' coach update](https://www.azcardinals.com/news/cardinals-offensive-line-finds-stability-delivers-best-performance-of-season) supports Beck if cleared, Slovis otherwise. [Dec 2 league report](https://www.nfl.com/news/nfl-news-roundup-latest-league-updates-from-wednesday-dec-2) says Beck missed practice and the club prepared as if Slovis starts; that is not a final designation. Branches are unweighted.

Latest reporting is a separate refresh note. The five scenario locks retain the original 2026-12-02T16:08:29Z QB decision reference and 2026-12-06 history cutoff. The fixed roster is the byte-verified 12:08:54Z snapshot, SHA-256 `83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1`. Earlier weekly status is not game-day availability.

## Rest of Sunday: starter cross-check

Club depth-chart leaders agree with the board for [Bryce Young](https://www.panthers.com/team/depth-chart), [Kirk Cousins](https://www.vikings.com/team/depth-chart), [Joe Burrow](https://www.bengals.com/team/depth-chart), [Jared Goff](https://www.detroitlions.com/team/depth-chart), [Michael Penix Jr.](https://www.atlantafalcons.com/team/depth-chart), [Jordan Love](https://www.packers.com/team/depth-chart), [Mason Rudolph](https://www.steelers.com/team/depth-chart), [Trevor Lawrence](https://www.jaguars.com/team/depth-chart), [Caleb Williams](https://www.chicagobears.com/team/depth-chart), [Baker Mayfield](https://www.buccaneers.com/team/depth-chart), [Kyle McCord](https://www.miamidolphins.com/team/depth-chart), [Bo Nix](https://www.denverbroncos.com/team/depth-chart), [Jayden Daniels](https://www.commanders.com/team/depth-chart), and [Cam Ward](https://www.tennesseetitans.com/team/depth-chart). These are expected identities, not official game-day clearances.

* CLE: the team [confirmed Shedeur Sanders](https://www.clevelandbrowns.com/news/shedeur-sanders-becomes-starting-quarterback-for-the-browns-ahead-of-week-13) over the stale Watson-first chart after Watson's season-ending injury.
* NO: the board's Spencer Rattler is supported as expected starter by [team reporting](https://www.neworleanssaints.com/news/morning-break-spencer-rattler-expected-to-start-vs-packers-kool-aid-mckinstry-earns-praise-new-orleans-news-headlines-12-2-2026) and [Moore's confirmation of Shough missing multiple weeks](https://www.nfl.com/news/nfl-news-roundup-latest-league-updates-from-wednesday-dec-2), notwithstanding the Shough-first depth chart.
* LAC: the board's DJ Uiagalelei is conditional. [The Week 13 unofficial depth chart](https://www.chargers.com/news/depth-chart-2026-season) still lists Herbert first and [Harbaugh reported concussion protocol](https://www.chargers.com/news/injury-update-justin-herbert-kimani-vidal-omarion-hampton-fantasy-week-13), with Uiagalelei the fallback. Recheck clearance and rebuild the affected LAC–TB feed if the identity changes; do not mark the existing feed unconditional on the current evidence.
* HOU: C.J. Stroud is the board identity and [club logs](https://www.houstontexans.com/team/players-roster/c-j-stroud/logs/2026/reg/) match his roster identity. No distinct Week 13 starter declaration was verified.

## Eligibility and upstream gaps

* All nine main Sunday research feeds had one or more provisional reconciliation flags when checked against board opportunity IDs and the Week 13 roster. There were 12 roster-ACT opportunity names not present in output, three missing roster joins, one RES opportunity omitted, and ten modeled non-ACT entries. Some absences may be valid; practice-squad DEV is not treated as a blanket game-day exclusion.
* Firm CAR–MIN stale feed: Legette was modeled despite [Dec 2 IR placement](https://www.panthers.com/news/panthers-place-xavier-legette-on-ir-activate-jonathon-brooks); activated Jonathon Brooks was absent and needs a returning-role allocation, not an assumed workload. Jauan Jennings appears in the prior feed despite [Minnesota's verified release](https://www.vikings.com/news/jauan-jennings-waived-cody-white-claimed-roster-moves-2026). Jordan Addison is a roster-ACT opportunity/coverage discrepancy, not proven game-day active.
* The two PHI–ARI relocks apply explicit official pre-cutoff roster exclusions for Devin Duvernay, Jaydon Blue, Elijah Mitchell and Marquise Brown. The former listed PHI names were not on the active roster. Ke'Shawn Williams joined Arizona's active roster per the same Duvernay notice; a target share is not assumed without sufficient evidence. For Slovis the scenario additionally excludes Beck. For Jones the scenario excludes Purdy.
* Main previously had 9/12 Sunday feeds, without BUF–NE, SF–NYG or PHI–ARI. PR #201 provided an earlier BUF–NE feed and four conditional files; their receipts are prior execution evidence only, not proof of a rerun on the repaired roster. Keep unresolved matchups out of the unconditional feed until starter verification. Game-day inactives and all affected board refreshes remain distinct requirements.

## Reproduction and verification

Requires #201 and #202 combined, the official exclusion overlay in `qb_conditionals.json`, and the pinned roster. Use an isolated destination, not a forecast directory.

```sh
PYTHON=/path/to/python bash research/sunday_w13_2026-12-06/run_qb_relocked.sh /tmp/isolated-sunday
python research/sunday_w13_2026-12-06/verify_qb_relocked.py /tmp/isolated-sunday
```

Uses the lock-derived QB IDs (no starter override), official exclusions, one serial worker, per-stage checkpoints, and separate scenario feeds. Bias is dependent on MC. Only the verifier may classify a case complete; it requires all primary cells, receipt provenance, cross-engine hash agreement, eligible starter IDs and absence of excluded IDs.
