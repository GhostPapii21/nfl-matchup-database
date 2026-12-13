"""Render REPORT tables from the JSON outputs (so every number in the tables is copied by code, not by hand)."""
import json
from pathlib import Path
H = Path(__file__).parent / "data"
E = json.load(open(H / "empirical_pairs.json")); S = json.load(open(H / "slip_history.json")); V = json.load(open(H / "copula_validation.json"))
def pair_row(p):
    ci = p["lift_ci95"]; return f"| {p['name']} | {p['n']:,} | {p['p_a']:.2f} / {p['p_b']:.2f} | **{p['lift']:.2f}** [{ci[0]:.2f}, {ci[1]:.2f}] | {p['seasons_lift_gt1']}/{p['seasons_n']} | {p['phi']:+.2f} |"
def pairs(group, names=None):
    rows = [p for p in E["pairs"] if p["group"] == group and (names is None or p["name"] in names)]
    return "| Pair (A x B, both hit) | n team-games | P(A) / P(B) | lift [95% CI] | seasons with lift>1 | phi |\n|---|---|---|---|---|---|\n" + "\n".join(pair_row(p) for p in rows)
def tiers():
    rows = [p for p in E["pairs"] if p["group"] == "cushion_tiers"]
    return "| Pair at cushion tier | n | P(A) / P(B) | lift [95% CI] | seasons>1 | phi |\n|---|---|---|---|---|---|\n" + "\n".join(pair_row(p) for p in rows)
def tri():
    return "| 3-leg set (all hit) | n | P(joint) | P if independent | lift [95% CI] |\n|---|---|---|---|---|\n" + "\n".join(f"| {t['name']} | {t['n']:,} | {t['p_joint']:.3f} | {t['p_if_indep']:.3f} | **{t['lift']:.2f}** [{t['lift_ci95'][0]:.2f}, {t['lift_ci95'][1]:.2f}] |" for t in E["three_leg"])
def buckets():
    rows = []
    for b in E["spread_bucket_leg_rates"]:
        f = lambda k: f"{b[k]['p']:.2f} (n={b[k]['n']})"
        rows.append(f"| {b['bucket']} | {b['team_games']} | {f('ev_RB1_rush_yds_med')} | {f('ev_R1_rec_yds_med')} | {f('ev_t_pass_att_med')} | {f('ev_t_rush_att_med')} |")
    return "| Team pre-game spread | team-games | RB1 rush yds over own median | R1 rec yds over own median | team pass att over median | team rush att over median |\n|---|---|---|---|---|---|\n" + "\n".join(rows)
def copula():
    return "| 3-leg set | n | observed lift | copula (pairwise tetrachoric) lift | error vs observed joint |\n|---|---|---|---|---|\n" + "\n".join(f"| {t['name']} | {t['n']:,} | {t['observed_lift']:.2f} | {t['copula_lift']:.2f} | {t['copula_error_pct_of_observed']:+.1f}% |" for t in V["triples"])
def tickets():
    T = S["nfl_tickets"]["by_leg_count"]
    r = "| Legs | settled n | wins | hit rate | priced n | median payout (x stake) | geo-mean per-leg payout | wins implied by price | cash ROI (n) |\n|---|---|---|---|---|---|---|---|---|\n"
    for t in T:
        if t["settled_tickets"] == 0: r += f"| {t['legs']} | 0 | - | unknown | - | - | - | - | - |\n"; continue
        hr = f"{t['hit_rate']:.1%}" if t["hit_rate"] is not None else "unknown"
        roi = f"{t['roi_cash']:+.0%} ({t['roi_tickets']})" if t["roi_cash"] is not None else "unknown"
        r += f"| {t['legs']} | {t['settled_tickets']} | {t['wins']} | {hr} | {t['priced_tickets']} | {t['median_decimal']} | {t['geo_mean_leg_decimal']} | {t['implied_wins_from_price']} | {roi} |\n"
    return r
def bysrc():
    d = S["nfl_tickets"]["cash_roi_by_source"]
    return "| Source window | dates | tickets | wins | stake $ | returned $ | ROI |\n|---|---|---|---|---|---|---|\n" + "\n".join(f"| {k} | {v['dates'][0]} to {v['dates'][1]} | {v['tickets']} | {v['wins']} | {v['stake']} | {v['returned']} | {v['roi']:+.0%} |" for k, v in d.items())
def legs():
    L = S["nfl_legs"]
    cat = "| Leg type | hit | miss | n | hit rate |\n|---|---|---|---|---|\n" + "\n".join(f"| {k} | {v['hit']} | {v['miss']} | {v['n']} | {v['rate']:.0%} |" for k, v in L["by_category"].items())
    sz = "| Ticket size | tickets (fully graded) | won | mean share of legs hit | exactly 1 miss | 2 misses | 3+ misses | expected wins if legs independent at pooled rate |\n|---|---|---|---|---|---|---|---|\n" + "\n".join(f"| {t['legs']} | {t['tickets']} | {t['won']} | {t['mean_frac_legs_hit']:.0%} | {t['exactly_one_miss']} | {t['two_misses']} | {t['three_plus']} | {t['independent_expected_wins']} |" for t in L["by_ticket_size_fully_graded"])
    return cat, sz
def model():
    M = S["model_built_same_game_slips_wk4_9_BACKTEST"]["by_family_and_leg_count"]
    return "| Family (same game) | legs | n | realized hit | mean sim joint p | mean independent p |\n|---|---|---|---|---|---|\n" + "\n".join(f"| {m['family']} | {m['legs']} | {m['n']} | {m['hit_rate']:.1%} | {m['mean_p_joint']:.3f} | {m['mean_p_indep']:.3f} |" for m in M)
def nba():
    return "| Group | legs | settled slips | wins | hit rate | mean payout x | mean real-price break-even |\n|---|---|---|---|---|---|---|\n" + "\n".join(f"| {r['group']} | {r['legs']} | {r['n']} | {r['wins']} | {r['hit_rate']:.0%} | {r['mean_decimal']} | {r['mean_real_price_breakeven']:.1%} |" for r in S["nba"]["table"] if r["group"] in ("all", "holdout", "retro"))
def hold():
    return "| Legs | payout x stake | American | hold if each leg is a true 50% | break-even ticket hit rate |\n|---|---|---|---|---|\n" + "\n".join(f"| {t['legs']} | {t['payout_multiple']} | +{t['american']} | {t['hold_if_each_leg_is_50pct']:.1%} | {t['break_even_hit_rate']:.1%} |" for t in S["arithmetic_hold_at_minus110"])
if __name__ == "__main__":
    cat, sz = legs()
    out = dict(same=pairs("same_team"), script=pairs("script"), opp=pairs("opposing"), tiers=tiers(), tri=tri(), buckets=buckets(), copula=copula(), tickets=tickets(), bysrc=bysrc(), legcat=cat, legsz=sz, model=model(), nba=nba(), hold=hold(),
               placebo="\n".join(f"- {p['name']}: lift {p['lift']:.2f} [{p['lift_ci95'][0]:.2f}, {p['lift_ci95'][1]:.2f}], n={p['n']:,}" for p in E["placebo_control"]))
    json.dump(out, open("/tmp/sgp_tables.json", "w"))
    print({k: len(v) for k, v in out.items()})
