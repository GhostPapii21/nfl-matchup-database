"""Build tonight's NE@KC slips with Grok's pod generator (PR 357, slips/pod_pricer.py + slips/joint.py).

Leg chances = FanDuel ladder price with the rung tax removed (anchored to the two-way no-vig main line),
then moved by our read (READS below, each with its reason). Joint chances = rank copula on the play-by-play
sim's 4,000 paired trials: every leg hits in a trial when that trial's rank for the stat clears the leg's
chance, so the sim supplies only the dependence between legs, never the marginals.

The generator validates each pair (conflict rules + archetypes) and prices 2-leg pods from the trials.
It has no single-game 5-6 leg mode (its assembler needs 3 different games), so the whole slip is priced
with slips/joint.joint_from_hits on the same trials.

python build_slips.py <sim.pkl> <direct_lines.json> <out_dir>
"""
import json, os, pickle, sys
from datetime import datetime, timezone
from itertools import combinations

import numpy as np
import pandas as pd

sys.path.insert(0, os.environ.get("PODS_DIR", "/home/user/pods"))  
from slips.pod_pricer import PodLeg, validate_pod_pair, price_pod_from_sim  # noqa: E402
from slips.joint import joint_from_hits  # noqa: E402
from betmath.odds import american_to_decimal, decimal_to_american, implied_prob  # noqa: E402

SIM, LINES, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
GID = "2026_15_NE_KC"
s = pickle.load(open(SIM, "rb"))
rows = pd.DataFrame(json.load(open(LINES))["rows"])
retrieved = json.load(open(LINES)).get("retrieved_utc")
fd = rows[rows.book == "fanduel"]
pin = rows[rows.book == "pinnacle"]
rng = np.random.default_rng(2112)
N = len(s["pts"]["KC"])

SIMNAME = {"Kenneth Walker III": "K.Walker", "Travis Kelce": "T.Kelce", "Rashee Rice": "R.Rice",
           "Rhamondre Stevenson": "R.Stevenson", "Hunter Henry": "H.Henry", "Mack Hollins": "M.Hollins",
           "Romeo Doubs": "R.Doubs", "Xavier Worthy": "X.Worthy", "Emmett Johnson": "E.Johnson"}
STAT = {"rush_yards": "rush_yds", "rec_yards": "rec_yds", "receptions": "receptions"}


def sim_player(name):
    for pid, p in s["players"].items():
        if p["name"] == SIMNAME[name]:
            return p
    raise KeyError(name)


def ranks(v):
    """Uniform ranks with random tie-breaking (0 receptions in 30% of trials must not tie into one block)."""
    v = np.asarray(v, float) + rng.uniform(0, 1e-6, len(v))
    return (np.argsort(np.argsort(v)) + 0.5) / len(v)


def two_way_fair(book_rows, player, market, line):
    r = book_rows[(book_rows.player.str.startswith(player.split(" III")[0])) & (book_rows.market == market) & (book_rows.line == line)]
    o, u = r[r.side == "Over"].american, r[r.side == "Under"].american
    if o.empty or u.empty:
        return None
    po, pu = implied_prob(float(o.iloc[0])), implied_prob(float(u.iloc[0]))
    return po / (po + pu)


def ladder(player, market):
    """FanDuel over-ladder {threshold: american}. Alt yards ladder rungs are 'X.5' -> X+1 and up."""
    alt = {"rush_yards": "alt_rushing_yards", "rec_yards": "alt_receiving_yards"}.get(market)
    if alt:
        r = fd[(fd.player.str.startswith(player.split(" III")[0])) & (fd.market == alt)]
    else:
        r = fd[(fd.player.str.startswith(player.split(" III")[0])) & (fd.market == "receptions") & (fd.side == "Over")]
    return {float(l): float(a) for l, a in zip(r.line, r.american)}


def rung_tax(player, market):
    """Ratio fair/implied at the main line: FanDuel main two-way no-vig over vs its own alt-rung price there."""
    main = {"rush_yards": "rushing_yards", "rec_yards": "receiving_yards", "receptions": "receptions"}[market]
    m = fd[(fd.player.str.startswith(player.split(" III")[0])) & (fd.market == main) & (fd.side == "Under")]
    lad = ladder(player, market)
    best = None
    for line in m.line:
        fair = two_way_fair(fd, player, main, float(line))
        near = [l for l in lad if abs(l - float(line)) <= 2]
        if fair and near:
            l = min(near, key=lambda x: abs(x - float(line)))
            best = (fair / implied_prob(lad[l]), float(line), fair)
    return best or (0.94, None, None)   # no anchor: typical FanDuel alt-rung tax (~6 pts at 50%)


LEGS = {}


def add_leg(key, player, team, market, line, read_shift, why):
    """line = FanDuel rung (e.g. 59.5 for 60+). read_shift = our probability-point move vs the fair price."""
    lad = ladder(player, market)
    am = lad[line]
    k, anchor_line, anchor_fair = rung_tax(player, market)
    fair = min(0.97, implied_prob(am) * k)
    ours = float(np.clip(fair + read_shift, 0.02, 0.97))
    p = sim_player(player)
    u = ranks(p[STAT[market]])
    hits = u > (1 - ours)
    LEGS[key] = dict(key=key, player=player, team=team, market=market, line=line, fd_american=am,
                     fd_implied=round(implied_prob(am), 4), rung_tax_ratio=round(k, 3), anchor_main_line=anchor_line,
                     fair=round(fair, 4), ours=round(ours, 4), shift=read_shift, why=why,
                     sim_median=float(np.median(p[STAT[market]])), hits=hits,
                     pod=PodLeg(game_id=GID, market=market, selection=player, team=team, side="over",
                                line=1 - ours, book="FanDuel", american_odds=am, marginal_prob=ours,
                                role={"Kenneth Walker III": "RB1", "Rhamondre Stevenson": "RB1", "Travis Kelce": "TE1",
                                      "Hunter Henry": "TE1", "Rashee Rice": "WR1"}.get(player, ""),
                                sim_kind=f"u_{market}", sim_key=f"{team}|{player}", op=">"))
    SIMDICT["player_samples_cols"][f"u_{market}|{team}|{player}"] = u


SIMDICT = {"player_samples_cols": {}}

# ---- game line: KC moneyline, sim margin shifted so KC -10.5 matches Pinnacle's no-vig cover chance ----
H, A = s["pts"]["KC"].astype(float), s["pts"]["NE"].astype(float)
_k = pin[(pin.market == "spread") & (pin.side == "KC") & (pin.line == -10.5)].american
_n = pin[(pin.market == "spread") & (pin.side == "NE") & (pin.line == 10.5)].american
p_cover = (implied_prob(float(_k.iloc[0])) / (implied_prob(float(_k.iloc[0])) + implied_prob(float(_n.iloc[0])))
           if len(_k) and len(_n) else 0.49)
shift = float(np.quantile(H - A, 1 - p_cover) - 10.5)
Hs = H - shift
ml = fd[(fd.market == "moneyline")]
kc_ml = float(ml[ml.side.str.contains("Kansas|KC", regex=True)].american.iloc[0])
ne_ml = float(ml[~ml.side.str.contains("Kansas|KC", regex=True)].american.iloc[0])
p_ml_fair = implied_prob(kc_ml) / (implied_prob(kc_ml) + implied_prob(ne_ml))

# ---- our reads (probability-point moves off the fair price), each tied to the game script ----
add_leg("walker_60", "Kenneth Walker III", "KC", "rush_yards", 59.5, 0.00,
        "Bell cow again: 20 and 19 carries the last two games (E.Johnson 1 carry each). KC -10.5 leading script adds 4th-quarter carries. 60/59 yds those games, so step DOWN to 60+, not the 87.5 line.")
add_leg("walker_80", "Kenneth Walker III", "KC", "rush_yards", 79.5, -0.03,
        "Same volume case, but 3.0 yds/carry the last two weeks: we sit a touch under the market at 80+.")
add_leg("rice_3rec", "Rashee Rice", "KC", "receptions", 2.5, +0.03,
        "NE is the WR funnel: 166 WR yds/g allowed (#26), slot 11.1 yds/target, 69% zone. Rice 3+ catches in 5 of last 6, short game survives the wind.")
add_leg("rice_40", "Rashee Rice", "KC", "rec_yards", 39.5, +0.02,
        "Same WR-funnel matchup; 49+ in 4 of his last 6 full games.")
add_leg("kelce_30", "Travis Kelce", "KC", "rec_yards", 29.5, 0.00,
        "30+ in 7 of last 8 (14 the miss). NE is good vs TEs (44.9/g, #7), so we agree with the price, no step up.")
add_leg("stev_3rec", "Rhamondre Stevenson", "NE", "receptions", 2.5, +0.04,
        "Trailing script: NE +10.5 with a hurt DeVito in 20 mph wind = checkdowns. 4 catches on 5 targets in each of the last 3; KC pressure 34% and only 2.94 s to throw.")
add_leg("stev_20rec", "Rhamondre Stevenson", "NE", "rec_yards", 19.5, +0.01,
        "Same checkdown role, but yards after the catch vary (1 yard on 4 catches last week).")
add_leg("henry_20", "Hunter Henry", "NE", "rec_yards", 19.5, +0.03,
        "KC gives TEs the most catches in the league (6.3/g, #30) while shutting down WRs (#1). Henry 22+ in each of the last 6.")
add_leg("henry_3rec", "Hunter Henry", "NE", "receptions", 2.5, +0.03,
        "Same TE funnel; 3+ catches in 5 of last 7.")
add_leg("hollins_20", "Mack Hollins", "NE", "rec_yards", 19.5, -0.05,
        "Fade check: 2 catches on 9 targets last week, outside WR into KC's #2 WR defense and the wind. Kept only to show why he is off the slips.")

sim = {"arrays": {"fg_home": Hs, "fg_away": A},
       "player_samples": [dict() for _ in range(N)]}
for col, u in SIMDICT["player_samples_cols"].items():
    for i in range(N):
        sim["player_samples"][i][col] = float(u[i])
ml_leg = PodLeg(game_id=GID, market="moneyline", selection="Kansas City Chiefs", team="KC", side="home",
                line=0.0, book="FanDuel", american_odds=kc_ml, marginal_prob=p_ml_fair, role="")
ml_hits = Hs > A
LEGS["kc_ml"] = dict(key="kc_ml", player="Kansas City Chiefs", team="KC", market="moneyline", line=0, fd_american=kc_ml,
                     fd_implied=round(implied_prob(kc_ml), 4), fair=round(p_ml_fair, 4), ours=round(float(ml_hits.mean()), 4),
                     shift=0, why="Market win chance (sim margin shifted to Pinnacle's -10.5 cover price).", hits=ml_hits,
                     pod=ml_leg, rung_tax_ratio=None, anchor_main_line=None, sim_median=None)

# ---- 1) every pair through the generator: conflicts, archetype, sim-trial pod price ----
pair_rows = []
for a, b in combinations(LEGS, 2):
    la, lb = LEGS[a], LEGS[b]
    v = validate_pod_pair(la["pod"], lb["pod"])
    hits = np.column_stack([la["hits"], lb["hits"]])
    st = joint_from_hits(hits)
    pair_rows.append(dict(a=a, b=b, generator_valid=v.valid, generator_archetype=v.archetype,
                          generator_reasons=";".join(v.reasons), p_joint=round(st["p_joint"], 4),
                          p_indep=round(st["p_independent"], 4), lift=round(st["lift_joint_over_independent"], 3)))
pairs = pd.DataFrame(pair_rows)

# ---- 2) slips: 5-6 legs, 2-3 per team, all in one script ----
SLIPS = {
    "S1_script_core": ["walker_60", "rice_3rec", "kelce_30", "stev_3rec", "henry_20"],
    "S2_script_plus": ["walker_80", "rice_40", "kc_ml", "stev_3rec", "henry_3rec", "henry_20"],
    "S3_same_player_stacks": ["walker_60", "rice_3rec", "rice_40", "stev_3rec", "stev_20rec", "henry_20"],
}


def price_slip(keys):
    hits = np.column_stack([LEGS[k]["hits"] for k in keys])
    st = joint_from_hits(hits)
    dec = float(np.prod([american_to_decimal(LEGS[k]["fd_american"]) for k in keys]))
    fair_dec = float(np.prod([1 / LEGS[k]["fair"] for k in keys]))
    per_team = pd.Series([LEGS[k]["team"] for k in keys]).value_counts().to_dict()
    gen = []
    for a, b in combinations(keys, 2):
        v = validate_pod_pair(LEGS[a]["pod"], LEGS[b]["pod"])
        if not v.valid:
            gen.append(f"{a}+{b}: {';'.join(v.reasons)}")
    return dict(legs=keys, per_team=per_team, p_joint=round(st["p_joint"], 4),
                p_joint_ci95=[round(x, 4) for x in st["p_joint_wilson95"]], p_indep=round(st["p_independent"], 4),
                lift=round(st["lift_joint_over_independent"], 3), fair_american_ours=round(decimal_to_american(1 / st["p_joint"])),
                product_of_fd_prices=round(decimal_to_american(dec)), product_of_fair_prices_indep=round(decimal_to_american(fair_dec)),
                generator_pair_flags=gen)


slips = {name: price_slip(k) for name, k in SLIPS.items()}

os.makedirs(OUT, exist_ok=True)
legs_out = [{k: v for k, v in L.items() if k not in ("hits", "pod")} for L in LEGS.values()]
pairs.to_csv(os.path.join(OUT, "pairs_generator_check.csv"), index=False)
meta = {"built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "game_id": GID,
        "kickoff_utc": "2026-12-22T01:15:00Z", "lines_file": LINES, "lines_retrieved_utc": retrieved,
        "sim": {"as_of": s["as_of"], "data_through": s["max_data_ts"], "trials": N, "kc_margin_shift": round(shift, 2),
                "p_cover_target": round(p_cover, 4)},
        "generator": "PR 357 research/correlated-2leg-pods-20261221 @ 31101c14 (slips/pod_pricer.py validate_pod_pair, slips/joint.py joint_from_hits)",
        "legs": legs_out, "slips": slips}
json.dump(meta, open(os.path.join(OUT, "slips.json"), "w"), indent=1, default=float)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'generator_pair_flags'} for k, v in slips.items()}, indent=1, default=float))
for L in legs_out:
    print(f"{L['key']:12s} FD {L['fd_american']:+6.0f} impl {L['fd_implied']:.3f} fair {L['fair']:.3f} ours {L['ours']:.3f} tax {L['rung_tax_ratio']} simmed {L['sim_median']}")
print(pairs.sort_values('lift').to_string())
