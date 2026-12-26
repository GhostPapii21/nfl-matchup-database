"""Render frozen SLIPS.md + grading CSV from slips.json.  python render.py <slips.json> <out_dir> <freeze_label>"""
import json, os, sys
import pandas as pd

d = json.load(open(sys.argv[1])); OUT = sys.argv[2]; LABEL = sys.argv[3]
legs = {L["key"]: L for L in d["legs"]}
MK = {"rush_yards": ("rush yds", "rush_yds"), "rec_yards": ("rec yds", "rec_yds"), "receptions": ("receptions", "receptions"),
      "moneyline": ("moneyline", "moneyline")}
TITLE = {"S1_script_core": "Slip 1: script core (5 legs, highest hit chance)",
         "S2_script_plus": "Slip 2: script plus (6 legs, KC wins and leads on the ground, NE throws short)",
         "S3_same_player_stacks": "Slip 3: same-player stacks (6 legs, tests the pair Rico's history and our study say is strongest)"}


def leg_label(L):
    if L["market"] == "moneyline":
        return "KC moneyline"
    n = int(L["line"] + 0.5)
    return f"{L['player']} {n}+ {MK[L['market']][0]}"


def am(x):
    return f"{x:+.0f}"


lines = [f"# MNF NE @ KC slips (Claude) — FROZEN {LABEL}",
         "",
         f"Frozen {d['built_utc']} (kickoff 2026-12-22 01:15 UTC = 8:15 PM ET). Lines: FanDuel + Pinnacle pulled {d['lines_retrieved_utc']}. "
         f"Sim: 4,000 play-by-play trials, data through {d['sim']['data_through']}.",
         "",
         "## Game script (our read)",
         "- **KC 24, NE 13 range, KC controls it.** Market KC -10.5, total 36.5, wind 20 mph sustained / 31 gusts from the south at kickoff (NWS). Wind takes away deep throws for both QBs, so both offenses live short.",
         "- **KC wins on the ground.** Walker is the bell cow again: 20 and 19 carries in weeks 13-14, Emmett Johnson 1 carry in each. A leading KC grinds the 4th quarter. Walker has only run 3.0 yds/carry the last two weeks, so we step DOWN to 60+ instead of chasing the 87.5 line.",
         "- **KC's passing goes to Rice and Kelce short.** NE is a WR funnel: 166 WR yds/g allowed (#26), slot 11.1 yds per target, zone 69%. Mahomes is playing through a grade 1 hamstring (full practices), which favors quick throws.",
         "- **NE chases with checkdowns.** DeVito (ribs, questionable, expected to play) faces a 34% pressure rate and only threw for 163 last week. KC shuts down WRs (fewest WR catches allowed, #1) but gives TEs the most catches in the league (6.3/g). So NE's volume goes to Stevenson out of the backfield (4 catches on 5 targets in each of the last 3) and Hunter Henry (22+ yds in each of his last 6).",
         "- **Off the slips on purpose:** Hollins (2 of 9 last week, outside WR into KC's #2 WR defense and the wind), Douglas (questionable, ankle/hip), DeVito passing (wind + ribs), Emmett Johnson (lost the job), Downs (healthy but splits with Rice; not in our sim). No TD legs (TD legs were 6 of 11 losing legs on 12-06).",
         "- **What would break it:** NE keeps it close and KC throws more (Walker under 60), or DeVito can't finish and the rookie backup checks down even more (helps Stevenson, hurts Henry yardage).",
         "",
         "Our chance = FanDuel's price with the alt-rung tax removed (anchored to the two-way main line), moved by our read. Joint chance = the 4,000 sim trials, with every leg set to our chance (rank copula), so the sim only decides how legs move together.",
         ""]

rows = []
for name, s in d["slips"].items():
    lines += [f"## {TITLE.get(name, name)}", "",
              f"**{len(s['legs'])} legs** ({', '.join(f'{k} {v}' for k, v in s['per_team'].items())}). Product of FanDuel leg prices **{am(s['product_of_fd_prices'])}** "
              f"(FanDuel's real SGP price will be shorter). Our chance all hit **{s['p_joint']:.1%}** (95% range {s['p_joint_ci95'][0]:.1%}-{s['p_joint_ci95'][1]:.1%}), fair **{am(s['fair_american_ours'])}**. "
              f"Lift vs independent legs {s['lift']:.2f}.", "",
              "| leg | FanDuel | FanDuel says | our chance | why |", "|---|---|---|---|---|"]
    for k in s["legs"]:
        L = legs[k]
        lines.append(f"| {leg_label(L)} | {am(L['fd_american'])} | {L['fair']:.0%} | {L['ours']:.0%} | {L['why']} |")
        thr = 0 if L["market"] == "moneyline" else int(L["line"] + 0.5)
        rows.append(dict(model="Claude", slip_id=name, frozen_utc=d["built_utc"], game="NE_KC",
                         player="KC" if L["market"] == "moneyline" else L["player"], team=L["team"],
                         market=MK[L["market"]][1], threshold=thr, side="over", fd_odds=L["fd_american"], our_prob=L["ours"]))
    if s["generator_pair_flags"]:
        lines += ["", f"Grok's generator (PR 357) would reject {len(s['generator_pair_flags'])} of the "
                      f"{len(s['legs']) * (len(s['legs']) - 1) // 2} pairs in this slip, mostly as 'unclassified pair' "
                      "(not one of its 5 hand-coded types). Priced anyway with its joint.py on the sim trials."]
    lines.append("")

lines += ["## Grading", "",
          "`python -m rico_slips.grade_model_slips --csv rico_slips/data/model_slips_2026-12-21_NE_KC.csv --date 20261221 --refresh`",
          "Add Grok's and ChatGPT's legs to the same CSV (model = Grok / ChatGPT, one row per leg, threshold as FanDuel's X+ number) and the grader scores all three side by side.",
          ""]
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, "SLIPS.md"), "w").write("\n".join(lines))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "model_slips_2026-12-21_NE_KC.csv"), index=False)
print("\n".join(lines))
