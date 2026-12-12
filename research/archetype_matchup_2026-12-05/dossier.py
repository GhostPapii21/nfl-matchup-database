"""Plain-text pre-game dossier per receiver line, for the blind 'AI analyst' test. No outcomes, no dates, no backtest findings.

    python3 research/archetype_matchup_2026-12-05/dossier.py --weeks 11 12 --out /tmp/analyst
Writes <out>/dossiers.md (shuffled, ids only) and <out>/key.csv (id -> row index; keep away from the analyst).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402


def am(x):
    return "n/a" if x != x else (f"+{int(x)}" if x > 0 else f"{int(x)}")


def text(r, rid) -> str:
    dp = F.defense_by_pos(int(r["week"]))
    o = r["opp_def"]
    d = F.defense_table(int(r["week"])).loc[o]
    ps = str(r["pos"]).lower()
    L = [f"### {rid}: {r['player_name']} ({r['pos']}, {r['rec_team']}) vs {o}, week {int(r['week'])}",
         f"- FanDuel receiving yards line {r['line']:g} (over {am(r['over'])}, under {am(r.get('under', np.nan))}). Our sim engine median: "
         + (f"{r['engine_med']:.1f}" if r['engine_med'] == r['engine_med'] else "n/a") + ".",
         f"- Season so far ({int(r['games'])} games): {r['tgt_pg']:.1f} targets/g, {r['tshare']:.0%} target share, aDOT {r['adot']:.1f}, "
         f"{r['deep_share']:.0%} of targets 15+ air yds, catch rate {r['catch_rate']:.0%}, {r['ypt']:.1f} yds/target, YAC/rec {r['yac']:.1f}, "
         f"rec yds/g avg {r['ypg']:.1f}, median {r['med_g']:.1f}, game-to-game CV {r['cv']:.2f}, {r['expl_dep']:.0%} of yards from 20+ yd catches. "
         f"Tier: {r['archetype']} ({F.ARCHETYPES[r['archetype']].split(':')[0]}).",
         f"- Last 3 games: {F.last_n(r['gsis'], int(r['week']))}.",
         f"- {o} defense this season: {d.pass_yds_pg:.0f} pass yds/g allowed (rank {int(d.pass_yds_pg_z.__gt__(F.defense_table(int(r['week'])).pass_yds_pg_z).sum()) + 1} most of 32), "
         f"{dp.loc[o, ps + '_yds_pg']:.0f} yds/g and {dp.loc[o, ps + '_rec_pg']:.1f} rec/g to {r['pos']}s (rank {int(dp.loc[o, ps + '_yds_pg_rank'])}), "
         f"{dp.loc[o, 'pass_att_pg']:.1f} pass attempts faced/g, WR/TE yds/target {d.ypt:.2f} (deep {d.ypt_deep:.1f}, short {d.ypt_short:.1f}), "
         f"explosive (20+) rate on WR/TE targets {d.expl_rate:.1%}, YAC/rec allowed {d.yac:.1f}.",
         f"- {o} coverage (season, Sharp): man {r['man_pct']:.0f}%, single-high (middle closed) {r['mofc_pct']:.0f}%, two-high (middle open) {r['mofo_pct']:.0f}%. "
         + (f"Receiver's 2024-25 yds/target man minus zone {r['man_edge']:+.1f}, single-high minus two-high {r['high1_edge']:+.1f}."
            if r['man_edge'] == r['man_edge'] else "No 2024-25 coverage splits for this receiver."),
         f"- {o} regular starting CB/S/LB not playing: {r['def_out_names'] if isinstance(r['def_out_names'], str) and r['def_out_names'] else 'none'}.",
         f"- Game: total {r['total_line']:g}, {r['rec_team']} " + (f"favored by {r['team_fav']:g}" if r['team_fav'] > 0 else f"underdog by {-r['team_fav']:g}")
         + f", implied team total {r['implied_tt']:.1f}, {'dome' if r['dome'] else 'outdoors'}."]
    return "\n".join(L)


def text_from_sheet(r, rid) -> str:
    """Same dossier, built from a reads_matchup.csv row (live slate)."""
    def f(x, fmt="{:.1f}"):
        return "n/a" if x != x or x is None else fmt.format(x)
    pr = lambda x: am(x) if x == x else "n/a"
    L = [f"### {rid}: {r['player']} ({r['team']}) vs {r['opp']}, upcoming game",
         f"- FanDuel receiving yards line {r['fanduel_line']:g} (over {pr(r.get('main_price', np.nan))}). Our sim engine median: {f(r['engine_median'])}.",
         f"- Season so far: {r['profile']}. Rec/g {f(r['rec_pg'])}. Tier: {r['archetype']} ({F.ARCHETYPES.get(r['archetype'], '').split(':')[0]}).",
         f"- Last 3 games played: {r['last3']}.",
         f"- {r['opp']} defense this season: {f(r['opp_pass_yds_pg'], '{:.0f}')} pass yds/g allowed (rank {f(r['opp_pass_yds_rank'], '{:.0f}')} most of 32), "
         f"{f(r['opp_pos_yds_pg'], '{:.0f}')} yds/g and {f(r['opp_pos_rec_pg'])} rec/g to this position (rank {f(r['opp_pos_yds_rank'], '{:.0f}')}), "
         f"{f(r['opp_pass_att_faced_pg'])} pass attempts faced/g, WR/TE yds/target {f(r['opp_ypt'], '{:.2f}')} (deep {f(r['opp_ypt_deep'])}), "
         f"explosive (20+) rate on WR/TE targets {f(r['opp_expl_rate'] * 100 if r['opp_expl_rate'] == r['opp_expl_rate'] else np.nan)}%.",
         f"- {r['opp']} coverage (season, Sharp): man {f(r['opp_man_pct'], '{:.0f}')}%, single-high {f(r['opp_mofc_pct'], '{:.0f}')}%, two-high {f(r['opp_mofo_pct'], '{:.0f}')}%. "
         + (f"Receiver's 2024-25 yds/target man minus zone {r['man_minus_zone_ypt']:+.1f}, single-high minus two-high {r['single_minus_two_high_ypt']:+.1f}."
            if r['man_minus_zone_ypt'] == r['man_minus_zone_ypt'] else "No 2024-25 coverage splits for this receiver."),
         f"- {r['opp']} regular starting CB/S/LB listed Out/Doubtful: {r['opp_db_lb_out'] if isinstance(r['opp_db_lb_out'], str) else 'none'}; "
         f"questionable: {r['opp_db_lb_questionable'] if isinstance(r['opp_db_lb_questionable'], str) else 'none'}.",
         f"- Receiver's own injury report: {r.get('own_injury', 'none') if isinstance(r.get('own_injury'), str) else 'none'}. QB report: {r.get('qb_injury') if isinstance(r.get('qb_injury'), str) else 'none'}.",
         f"- Game: total {r['game_total']}, {r['team']} " + (f"favored by {r['team_fav']:g}" if r['team_fav'] > 0 else f"underdog by {-r['team_fav']:g}")
         + f", implied team total {r['implied_team_total']:.1f}. Weather: {r['weather'] if isinstance(r['weather'], str) and r['weather'] else 'n/a'}."]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", nargs="+", type=int, default=[11, 12])
    ap.add_argument("--out", default="/tmp/analyst")
    ap.add_argument("--sheet", help="reads_matchup.csv of a live slate: build dossiers from it instead of the backtest rows")
    a = ap.parse_args(argv)
    if a.sheet:
        d = pd.read_csv(a.sheet)
        d = d[(d.stat == "rec_yds") & d.archetype.isin(["ALPHA", "DEEP", "MID", "SHORT"])].reset_index(drop=True)
        d["rid"] = [f"S{i:03d}" for i in range(len(d))]
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "dossiers_live.md").write_text("\n\n".join(text_from_sheet(r, r["rid"]) for _, r in d.iterrows()))
        d[["rid", "game", "player", "team"]].to_csv(out / "key_live.csv", index=False)
        print(len(d), "live dossiers ->", out / "dossiers_live.md")
        return
    m = pd.read_csv(HERE / "main_rows.csv")
    y = m[(m.market == "receiving_yards") & m.archetype.isin(["ALPHA", "DEEP", "MID", "SHORT"]) & m.week.isin(a.weeks)].copy()
    y = y.dropna(subset=["lane_z"]).rename(columns={"gsis_id": "gsis", "player": "player_name"})
    y["player_name"] = y.player_name.str.title()
    y["mofc_pct"] = y.opp_def.map(F.coverage().mofc_pct)
    rng = np.random.default_rng(11)
    ids = rng.permutation(len(y))
    y["rid"] = [f"P{i:03d}" for i in ids]
    y = y.sort_values("rid")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    T = [text(r, r["rid"]) for _, r in y.iterrows()]
    half = (len(T) + 1) // 2
    (out / "dossiers_a.md").write_text("\n\n".join(T[:half]))
    (out / "dossiers_b.md").write_text("\n\n".join(T[half:]))
    y[["rid", "game_id", "gsis", "player_name"]].to_csv(out / "key.csv", index=False)
    print(len(y), "dossiers ->", out / "dossiers.md")


if __name__ == "__main__":
    main()
