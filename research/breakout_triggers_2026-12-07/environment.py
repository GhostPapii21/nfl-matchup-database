"""Why breakouts happen: the game environment, in-game and pre-game. 2024-2026.

python research/breakout_triggers_2026-12-07/environment.py --data /tmp/bt --out /tmp/bt/out

IN-GAME (what happened, 2026 wk10-13 graded games, every RB/WR/TE with a FanDuel line):
  share of the player's yards from his top 1 and top 2 plays, longest play, yards after catch (YAC) share and YAC over
  expected (nflverse xyac; wk10-12 only, ESPN week-13 logs have no YAC), team pressure allowed in the game (sack or QB
  hit per dropback), opponent defensive starters out (injury report Out/Doubtful), the opponent's tackling/explosive
  history. Classes: BREAKOUT (>= 1.5x line and +15), OVER, UNDER, CAPPED (<= half the line).
PRE-GAME (knowable before kickoff, tested like the other triggers: dev 2024, held out 2025 + 2026):
  opponent explosive pass plays allowed per game (20+), explosive run rate allowed (10+), YAC over expected allowed per
  catch (a tackling proxy), opponent pressure rate, own team pressure allowed (protection), opponent DB / LB / DL
  starters out, own OL starters out. "Starter" = 60%+ of snaps in his last 4 games before the week.
NOT AVAILABLE anywhere in the repo: broken / missed tackles, yards after contact, per-play coverage for 2026 (nflverse
2026 participation is not published), so "busted coverage" can only be inferred from big catches.
"""
from __future__ import annotations

import argparse
import glob
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from build import norm  # noqa: E402
from markets import wilson  # noqa: E402
from triggers import boot_lift  # noqa: E402

NV = "data/historical/nflverse"
PCOLS = ["game_id", "season", "week", "posteam", "defteam", "pass_attempt", "rush_attempt", "sack", "qb_hit", "qb_dropback",
         "yards_gained", "complete_pass", "yards_after_catch", "xyac_mean_yardage", "two_point_attempt", "receiver_player_id",
         "rusher_player_id", "qb_scramble"]
DB = {"CB", "S", "SS", "FS", "DB"}
LB = {"LB", "ILB", "OLB", "MLB"}
DL = {"DE", "DT", "NT", "DL"}
OL = {"T", "G", "C", "OL", "OT", "OG"}


def load_pbp(data):
    p = pd.concat([pd.read_parquet(f"{NV}/play_by_play_2024.parquet", columns=PCOLS),
                   pd.read_parquet(f"{data}/pbp_2025.parquet", columns=PCOLS),
                   pd.read_parquet(f"{NV}/pbp_2026_w1_12_pulled_20261201T1507Z.parquet", columns=PCOLS)], ignore_index=True)
    for f in sorted(glob.glob(f"{data}/wk13/2026_13_*.parquet")):
        p = pd.concat([p, pd.read_parquet(f).reindex(columns=PCOLS)], ignore_index=True)
    p = p[p.posteam.notna() & (p.two_point_attempt.fillna(0) != 1)]
    return p


def team_profiles(p):
    pa = p[p.pass_attempt == 1]
    ru = p[(p.rush_attempt == 1) & (p.qb_scramble.fillna(0) != 1)]
    db = p[(p.qb_dropback == 1) | (p.pass_attempt == 1)]
    cp = pa[pa.complete_pass == 1].copy()
    cp["yacoe"] = cp.yards_after_catch - cp.xyac_mean_yardage
    g = pd.DataFrame({
        "pass20": pa.assign(x=(pa.yards_gained >= 20)).groupby(["game_id", "defteam"]).x.sum(),
        "run10_rate": ru.assign(x=(ru.yards_gained >= 10)).groupby(["game_id", "defteam"]).x.mean(),
        "yacoe_allowed": cp.groupby(["game_id", "defteam"]).yacoe.mean(),
        "pressure_gen": db.assign(x=((db.sack == 1) | (db.qb_hit == 1))).groupby(["game_id", "defteam"]).x.mean(),
    }).reset_index().rename(columns={"defteam": "team"})
    o = db.assign(x=((db.sack == 1) | (db.qb_hit == 1))).groupby(["game_id", "posteam"]).x.mean().rename("pressure_allowed").reset_index()
    o = o.rename(columns={"posteam": "team"})
    g = g.merge(o, on=["game_id", "team"], how="outer")
    wk = p.groupby("game_id")[["season", "week"]].first()
    g = g.join(wk, on="game_id").sort_values(["season", "week"])
    for c in ["pass20", "run10_rate", "yacoe_allowed", "pressure_gen", "pressure_allowed"]:
        g[f"{c}_prior"] = g.groupby(["team", "season"])[c].transform(lambda s: s.shift(1).expanding().mean())
    g["n_prior_games"] = g.groupby(["team", "season"]).cumcount()
    return g


def starters_out(data):
    """Per team-week: number of DB / LB / DL / OL starters listed Out or Doubtful."""
    snaps = []
    for f in [f"{NV}/snap_counts_2024.parquet", f"{NV}/snaps_2025.parquet", f"{NV}/snaps_2026_w1_12_pulled_20261201T1507Z.parquet"]:
        snaps.append(pd.read_parquet(f, columns=["season", "week", "team", "player", "position", "offense_pct", "defense_pct"]))
    s = pd.concat(snaps)
    s["pct"] = np.where(s.position.isin(OL), s.offense_pct, s.defense_pct)
    s["nk"] = s.player.map(norm)
    s = s.sort_values(["season", "week"])
    inj = pd.concat([pd.read_parquet(f"{NV}/injuries/injuries_2024_pulled_20261113T0717Z.parquet"),
                     pd.read_parquet(f"{NV}/injuries_2025.parquet"), pd.read_parquet(f"{data}/inj2026.parquet")])
    inj = inj[inj.report_status.isin(["Out", "Doubtful"])].copy()
    inj["nk"] = inj.full_name.map(norm)
    rows = []
    for (season, team), d in s.groupby(["season", "team"]):
        weeks = sorted(d.week.unique()) + [max(d.week.unique()) + 1]
        for w in weeks:
            prev = d[d.week < w]
            if prev.week.nunique() < 2:
                continue
            wks = sorted(prev.week.unique())
            recent = prev[prev.week >= wks[-min(4, len(wks))]]
            avg = recent.groupby(["nk", "position"]).pct.mean().reset_index()
            last3 = set(prev[prev.week >= sorted(prev.week.unique())[-min(3, prev.week.nunique())]].nk)
            st = avg[(avg.pct >= .6) & avg.nk.isin(last3)]
            out = set(inj[(inj.season == season) & (inj.team == team) & (inj.week == w)].nk)
            o = st[st.nk.isin(out)]
            rows.append({"season": season, "team": team, "week": w, "db_out": int(o.position.isin(DB).sum()),
                         "lb_out": int(o.position.isin(LB).sum()), "dl_out": int(o.position.isin(DL).sum()),
                         "ol_out": int(o.position.isin(OL).sum()), "names_out": ";".join(o.nk)})
    return pd.DataFrame(rows)


TRIG = {
    "opp_gives_up_explosive_passes (top 25%)": (lambda r: r.opp_pass20_prior >= r.q_pass20, {"player_receiving_yards", "player_receptions"}),
    "opp_poor_tackling_after_catch (YACOE top 25%)": (lambda r: r.opp_yacoe_allowed_prior >= r.q_yacoe, {"player_receiving_yards", "player_receptions"}),
    "opp_gives_up_explosive_runs (top 25%)": (lambda r: r.opp_run10_rate_prior >= r.q_run10, {"player_rushing_yards"}),
    "own_protection_strong (pressure allowed bottom 25%)": (lambda r: r.own_pressure_allowed_prior <= r.q_prot, None),
    "opp_pass_rush_weak (pressure gen bottom 25%)": (lambda r: r.opp_pressure_gen_prior <= r.q_rush, {"player_receiving_yards", "player_receptions"}),
    "opp_2plus_DB_starters_out": (lambda r: r.opp_db_out >= 2, {"player_receiving_yards", "player_receptions"}),
    "opp_LB_starter_out": (lambda r: r.opp_lb_out >= 1, None),
    "opp_2plus_DL_starters_out": (lambda r: r.opp_dl_out >= 2, {"player_rushing_yards"}),
    "own_2plus_OL_starters_out": (lambda r: r.own_ol_out >= 2, None),
}


def main():
    import argparse as _a
    ap = _a.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    p = load_pbp(a.data)
    prof = team_profiles(p)
    so = starters_out(a.data)
    r = pd.read_parquet(f"{a.out}/rows_prepped.parquet")
    cols = ["pass20_prior", "run10_rate_prior", "yacoe_allowed_prior", "pressure_gen_prior"]
    r = r.merge(prof[["game_id", "team"] + cols].rename(columns={"team": "opp", **{c: f"opp_{c}" for c in cols}}), on=["game_id", "opp"], how="left")
    r = r.merge(prof[["game_id", "team", "pressure_allowed_prior"]].rename(columns={"pressure_allowed_prior": "own_pressure_allowed_prior"}),
                on=["game_id", "team"], how="left")
    r = r.merge(so.rename(columns={"team": "opp", "db_out": "opp_db_out", "lb_out": "opp_lb_out", "dl_out": "opp_dl_out",
                                   "ol_out": "x_ol", "names_out": "opp_names_out"}).drop(columns=["x_ol"]),
                on=["season", "week", "opp"], how="left")
    r = r.merge(so[["season", "team", "week", "ol_out"]].rename(columns={"ol_out": "own_ol_out"}), on=["season", "week", "team"], how="left")
    # quartile cut points from 2024 only (dev)
    dev = r[r.season == 2024].drop_duplicates(["game_id", "team"])
    r["q_pass20"] = dev.opp_pass20_prior.quantile(.75)
    r["q_yacoe"] = dev.opp_yacoe_allowed_prior.quantile(.75)
    r["q_run10"] = dev.opp_run10_rate_prior.quantile(.75)
    r["q_prot"] = dev.own_pressure_allowed_prior.quantile(.25)
    r["q_rush"] = dev.opp_pressure_gen_prior.quantile(.25)
    r.to_parquet(f"{a.out}/rows_env.parquet")
    print("coverage: opp_db_out known", r.opp_db_out.notna().mean().round(3), "yacoe", r.opp_yacoe_allowed_prior.notna().mean().round(3))
    out = []
    for name, (rule, mk) in TRIG.items():
        for market in ["player_receiving_yards", "player_rushing_yards", "player_receptions"]:
            if mk and market not in mk:
                continue
            d = r[(r.market == market)]
            fire = rule(d).fillna(False).astype(bool)
            step = 1 if market == "player_receptions" else 10
            row = {"trigger": name, "market": market[7:]}
            for s in (2024, 2025, 2026):
                m = d.season == s
                on, off = d[m & fire], d[m & ~fire]
                row[f"{s}_n"] = len(on)
                row[f"{s}_lift"] = on.breakout.mean() / off.breakout.mean() if len(on) and off.breakout.mean() else np.nan
            ho = d.season >= 2025
            on, off = d[ho & fire], d[ho & ~fire]
            lo, hi = boot_lift(on.breakout, off.breakout)
            row.update({"ho_n": len(on), "ho_lift": on.breakout.mean() / off.breakout.mean() if len(on) else np.nan, "ho_lift_lo": lo,
                        "ho_lift_hi": hi,
                        "ho_over_main": (on.actual > on.line).mean(), "ho_over_main_off": (off.actual > off.line).mean(),
                        f"ho_clears_plus{step}": (on.actual > on.line + step).mean(),
                        f"ho_clears_plus{step}_off": (off.actual > off.line + step).mean()})
            same = all(row[f"{s}_lift"] > 1 for s in (2024, 2025, 2026) if row[f"{s}_n"] >= 10)
            row["holds"] = bool(same and len(on) >= 30 and lo > 1)
            out.append(row)
    t = pd.DataFrame(out)
    t.to_csv(f"{a.out}/environment_triggers.csv", index=False)
    pd.set_option("display.width", 260)
    print(t.round(3).to_string(index=False))

    # IN-GAME breakdown for 2026 wk10-13 graded games
    pl = p[(p.season == 2026) & (p.week >= 10)].copy()
    rec = pl[(pl.pass_attempt == 1) & (pl.complete_pass == 1) & pl.receiver_player_id.notna()][
        ["game_id", "posteam", "receiver_player_id", "yards_gained", "yards_after_catch", "xyac_mean_yardage"]].rename(columns={"receiver_player_id": "pid"})
    rus = pl[(pl.rush_attempt == 1) & pl.rusher_player_id.notna()][["game_id", "posteam", "rusher_player_id", "yards_gained"]].rename(columns={"rusher_player_id": "pid"})
    g = r[(r.season == 2026) & (r.week >= 10) & r.market.isin(["player_receiving_yards", "player_rushing_yards"])].copy()
    rows = []
    for x in g.itertuples():
        src = rec if x.market == "player_receiving_yards" else rus
        pp = src[(src.game_id == x.game_id) & (src.pid == x.pid)].yards_gained.sort_values(ascending=False)
        tot = pp.sum()
        top1 = pp.iloc[0] if len(pp) else 0
        top2 = pp.iloc[:2].sum() if len(pp) else 0
        yac = src[(src.game_id == x.game_id) & (src.pid == x.pid)]
        rows.append({"game_id": x.game_id, "player": x.player, "pos": x.pos, "market": x.market[7:], "line": x.line, "actual": x.actual,
                     "cls": "BREAKOUT" if x.breakout else ("CAPPED" if x.supp else ("OVER" if x.actual > x.line else "UNDER")),
                     "plays": len(pp), "longest": top1, "top1_share": top1 / tot if tot > 0 else np.nan,
                     "top2_share": top2 / tot if tot > 0 else np.nan, "yards_without_top1": tot - top1,
                     "cleared_without_top1": (tot - top1) > x.line,
                     "yac_share": (yac.yards_after_catch.sum() / tot) if x.market == "player_receiving_yards" and tot > 0 and yac.yards_after_catch.notna().any() else np.nan,
                     "yacoe": (yac.yards_after_catch - yac.xyac_mean_yardage).sum() if x.market == "player_receiving_yards" and yac.xyac_mean_yardage.notna().any() else np.nan,
                     "vol_vs_l8": (x.targets / x.targets_l8 if x.market == "player_receiving_yards" else x.carries / x.carries_l8) if (x.targets_l8 if x.market == "player_receiving_yards" else x.carries_l8) else np.nan,
                     "opp_db_out": x.opp_db_out, "opp_lb_out": x.opp_lb_out, "opp_dl_out": x.opp_dl_out, "opp_names_out": x.opp_names_out,
                     "opp_pass20_prior": x.opp_pass20_prior, "opp_run10_prior": x.opp_run10_rate_prior,
                     "opp_yacoe_prior": x.opp_yacoe_allowed_prior, "own_ol_out": x.own_ol_out})
    ig = pd.DataFrame(rows)
    # in-game team pressure allowed per game
    db = pl[(pl.qb_dropback == 1) | (pl.pass_attempt == 1)]
    pr = db.assign(x=((db.sack == 1) | (db.qb_hit == 1))).groupby(["game_id", "posteam"]).x.mean()
    ig.to_csv(f"{a.out}/ingame_breakdown.csv", index=False)
    summ = ig.groupby(["market", "cls"]).agg(n=("player", "size"), top1_share=("top1_share", "mean"), top2_share=("top2_share", "mean"),
                                              longest=("longest", "median"), cleared_without_top1=("cleared_without_top1", "mean"),
                                              yac_share=("yac_share", "mean"), yacoe=("yacoe", "mean"), vol_vs_l8=("vol_vs_l8", "median"),
                                              opp_db_out=("opp_db_out", "mean"), opp_dl_out=("opp_dl_out", "mean"))
    summ.round(3).to_csv(f"{a.out}/ingame_summary.csv")
    print(summ.round(3).to_string())
    # what made each breakout: tag drivers
    b = ig[ig.cls == "BREAKOUT"].copy()
    b["big_play"] = (b.top1_share >= .35) & (b.longest >= 25)
    b["volume"] = b.vol_vs_l8 >= 1.3
    b["after_catch"] = b.yac_share >= .5
    b["def_starters_out"] = (b.opp_db_out.fillna(0) + b.opp_lb_out.fillna(0)) >= 2
    b["leaky_def_history"] = np.where(b.market == "receiving_yards", b.opp_pass20_prior >= r.q_pass20.iloc[0], b.opp_run10_prior >= r.q_run10.iloc[0])
    b.to_csv(f"{a.out}/breakouts_tagged.csv", index=False)
    print(b[["game_id", "player", "market", "line", "actual", "longest", "top1_share", "cleared_without_top1", "vol_vs_l8", "yac_share",
             "big_play", "volume", "after_catch", "def_starters_out", "leaky_def_history"]].round(2).to_string(index=False))
    print("driver shares among", len(b), "breakouts:", b[["big_play", "volume", "after_catch", "def_starters_out", "leaky_def_history"]].mean().round(2).to_dict())
    print("cleared the line even without the top play:", b.cleared_without_top1.mean().round(2))
    c = ig[ig.cls == "CAPPED"]
    print("capped players:", len(c), "median vol_vs_l8", c.vol_vs_l8.median(), "median longest", c.longest.median())


if __name__ == "__main__":
    main()
