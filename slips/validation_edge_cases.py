
"""Edge-case stress tests for the 2-legs-per-game constraint and conflict rules.

Research only. Not validated. Not betting advice.
Run: python3 -m slips.validation_edge_cases
"""
from __future__ import annotations

import json
from pathlib import Path

from slips.pod_pricer import PodLeg, validate_pod_pair, price_pod_bivariate, sim_leg_hits
from slips.slip_assembler import validate_slip_structure

OUT = Path(__file__).resolve().parent / "validation"


def L(game, market, sel, team, side, line, book="FanDuel", odds=-110, role="", gm=False, p=0.55):
    return PodLeg(game, market, sel, team, side, line, book, odds, role=role, is_game_market=gm, marginal_prob=p)


def pod(game, team="KC"):
    a = L(game, "pass_completions", f"QB_{team}", team, "over", 22.5, role="QB1", p=0.58)
    b = L(game, "receptions", f"SLOT_{team}", team, "over", 5.5, role="SLOT_WR", p=0.57)
    return price_pod_bivariate(a, b, 215, sgp_book="FanDuel", n_trials=2000, seed=3)


def main():
    rows = []

    def pair_case(name, a, b, expect, rho=None):
        v = validate_pod_pair(a, b, override_rho=rho)
        got = "REJECT" if not v.valid else "ALLOW"
        rows.append({"case": name, "expected": expect, "got": got, "pass": got == expect,
                     "reasons": ";".join(v.reasons), "archetype": v.archetype})

    def slip_case(name, pods, extras, k, expect, **kw):
        v = validate_slip_structure(pods, extras, k, **kw)
        got = "REJECT" if not v.valid else "ALLOW"
        rows.append({"case": name, "expected": expect, "got": got, "pass": got == expect,
                     "reasons": ";".join(v.reasons), "archetype": ""})

    wr = L("G1", "receptions", "WR_KC", "KC", "over", 4.5, role="WR1")
    pair_case("game total under + same-game player over", L("G1", "total", "Total", "GAME", "under", 45.5, gm=True), wr, "REJECT")
    pair_case("team total under + same-team player over", L("G1", "team_total", "KC TT", "KC", "under", 22.5, gm=True), wr, "REJECT")
    pair_case("opposing RB rush overs", L("G1", "rushing_yards", "RB_KC", "KC", "over", 60.5, role="RB1"),
              L("G1", "rushing_yards", "RB_BUF", "BUF", "over", 55.5, role="RB1"), "REJECT")
    pair_case("RB rush over + own pass volume over", L("G1", "rushing_yards", "RB_KC", "KC", "over", 60.5, role="RB1"),
              L("G1", "pass_completions", "QB_KC", "KC", "over", 22.5, role="QB1"), "REJECT")
    pair_case("same-player redundant stack (rec yds + receptions)", L("G1", "receiving_yards", "WR_KC", "KC", "over", 55.5), wr, "REJECT")
    pair_case("passing yards leg (standing ban)", L("G1", "passing_yards", "QB_KC", "KC", "over", 250.5, role="QB1"),
              L("G1", "receiving_yards", "WR_KC", "KC", "over", 55.5, role="WR1"), "REJECT")
    pair_case("passing yards ban with manual rho=0.6", L("G1", "pass_yards", "QB_KC", "KC", "over", 250.5, role="QB1"),
              L("G1", "receiving_yards", "WR_KC", "KC", "over", 55.5, role="WR1"), "REJECT", rho=0.6)
    pair_case("same-player stack with manual rho=0.6", L("G1", "rec_yards", "WR_KC", "KC", "over", 55.5), wr, "REJECT", rho=0.6)
    pair_case("negative correlation override rho=-0.2", L("G1", "pass_completions", "QB_KC", "KC", "over", 22.5, role="QB1"),
              L("G1", "receptions", "SLOT_KC", "KC", "over", 5.5, role="SLOT_WR"), "REJECT", rho=-0.2)
    pair_case("insufficient positive correlation (unclassified pair)", L("G1", "rushing_yards", "RB_KC", "KC", "under", 60.5, role="RB1"),
              L("G1", "receptions", "WR_BUF", "BUF", "under", 4.5, role="WR1"), "REJECT")
    pair_case("zone-beater duo (completions + slot receptions)", L("G1", "pass_completions", "QB_KC", "KC", "over", 22.5, role="QB1"),
              L("G1", "receptions", "SLOT_KC", "KC", "over", 5.5, role="SLOT_WR"), "ALLOW")
    pair_case("case-different game ids 'g1' vs 'G1' treated as same game", L("g1", "pass_completions", "QB_KC", "KC", "over", 22.5, role="QB1"),
              L("G1", "receptions", "SLOT_KC", "KC", "over", 5.5, role="SLOT_WR"), "ALLOW")
    for bad in ("BetRivers", "Circa", "bet365", "Kalshi", "Polymarket"):
        try:
            L("G1", "receptions", "WR_KC", "KC", "over", 4.5, book=bad)
            got = "ALLOW"
        except ValueError:
            got = "REJECT"
        rows.append({"case": f"unapproved leg book {bad}", "expected": "REJECT", "got": got, "pass": got == "REJECT",
                     "reasons": "unapproved book", "archetype": ""})
        try:
            price_pod_bivariate(L("G1", "pass_completions", "QB_KC", "KC", "over", 22.5, role="QB1"),
                                L("G1", "receptions", "SLOT_KC", "KC", "over", 5.5, role="SLOT_WR"), 215, sgp_book=bad, n_trials=500)
            got = "ALLOW"
        except ValueError:
            got = "REJECT"
        rows.append({"case": f"unapproved SGP quote book {bad}", "expected": "REJECT", "got": got, "pass": got == "REJECT",
                     "reasons": "unapproved_sgp_book", "archetype": ""})

    p1, p2, p3 = pod("G1", "KC"), pod("G2", "BUF"), pod("G3", "DET")
    p1b = pod("g1", "NE")
    gl4 = L("G4", "total", "G4 Total", "GAME", "over", 44.5, gm=True)
    ml5 = L("G5", "moneyline", "G5 ML", "X", "home", 0.0, gm=True)
    sp4 = L("G4", "spread", "X -3.5", "X", "home", -3.5, gm=True)
    prop_same = L("G1", "rec_yards", "TE_KC", "KC", "over", 30.5, role="TE1")
    prop_other = L("G4", "receptions", "WR_X", "X", "over", 3.5, role="WR2")
    slip_case("3rd player prop in same game as a pod (7-leg extra)", [p1, p2, p3], [prop_same], 7, "REJECT")
    slip_case("7-leg extra = game total over in distinct game", [p1, p2, p3], [gl4], 7, "ALLOW")
    slip_case("7-leg extra = spread in distinct game", [p1, p2, p3], [sp4], 7, "ALLOW")
    slip_case("7-leg extra = moneyline in distinct game", [p1, p2, p3], [ml5], 7, "ALLOW")
    slip_case("7-leg extra = player prop in distinct game", [p1, p2, p3], [prop_other], 7, "REJECT")
    slip_case("8-leg extras = spread + ML in two distinct games", [p1, p2, p3], [sp4, ml5], 8, "ALLOW")
    slip_case("8-leg extras both in the same game", [p1, p2, p3], [gl4, sp4], 8, "REJECT")
    slip_case("7-leg extra game line sharing pod game", [p1, p2, p3], [L("G2", "total", "G2 Total", "GAME", "over", 44.5, gm=True)], 7, "REJECT")
    slip_case("extra game-total under on same game as pod with player overs", [p1, p2, p3],
              [L("G1", "total", "G1 Total", "GAME", "under", 44.5, gm=True)], 7, "REJECT")
    slip_case("overlapping pod games ('G1' and 'g1') in 6-leg", [p1, p1b, p2], [], 6, "REJECT")
    slip_case("5-leg +1 = single player prop from distinct 3rd game", [p1, p2], [prop_other], 5, "ALLOW", five_leg_plus_one="player_prop")
    slip_case("5-leg +1 = game line, strict player-prop mode", [p1, p2], [gl4], 5, "REJECT", five_leg_plus_one="player_prop")
    slip_case("5-leg +1 = game line, default mode (Rico's call pending; flagged)", [p1, p2], [gl4], 5, "ALLOW")
    slip_case("5-leg +1 from a pod game", [p1, p2], [L("G1", "receptions", "WR_KC2", "KC", "over", 3.5)], 5, "REJECT")
    slip_case("6-leg with three distinct pods", [p1, p2, p3], [], 6, "ALLOW")

    OUT.mkdir(exist_ok=True)
    import csv
    with open(OUT / "edge_case_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for r in rows:
        print(f'{"PASS" if r["pass"] else "FAIL"} | {r["case"]} | expected {r["expected"]} | got {r["got"]} | {r["reasons"]}')
    print(f"edge cases: {sum(r['pass'] for r in rows)}/{len(rows)} as expected")


if __name__ == "__main__":
    main()
