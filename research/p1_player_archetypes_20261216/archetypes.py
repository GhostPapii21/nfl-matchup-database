"""P1 league-wide player archetype intelligence (BNRN-28). Research only. Not validated. Not betting advice.

Point-in-time, multi-label archetype profiles for WR / TE / RB on all 32 teams, built only from 2026 games with
week < as-of week (no future leakage), plus QB target allocation, opportunity migration, receiver production
mechanism, TE/RB defensive allowances and Defensive Injury Intelligence 2.0.

Every output row carries projection_ready=False and production_weight=0.0. Nothing here is read by pregame/,
tools/receiver_tier_scorer.py, tools/sunday_sim_orchestrator.py or the shared ledger.

Sources (all already in the repo; public nflverse CC-BY 4.0, PFR advanced stats and FTN charting via nflverse):
  pbp 2026 w1-14, FTN charting 2026 w1-14, snap counts 2026 w1-14, PFR advanced weekly rec/rush/def 2026 w1-14,
  NGS receiving weekly 2026 (w1-13), weekly rosters 2026, ESPN depth charts 2026 (last snapshot 2026-10-09),
  official injury reports 2026 w1-14 (nflverse pull 2026-12-16T03:50Z, same file as PR #316),
  history_route_coverage_2023_25.csv (prior-season route tree + man/zone splits, analysis/receiver_breakdown).
"""
from __future__ import annotations

import glob
import os

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
NV = os.path.join(ROOT, "data", "historical", "nflverse")
FLAGS = {"projection_ready": False, "production_weight": 0.0}
SEASON = 2026

SOURCES = {
    "pbp": "pbp_2026_w1_14_pulled_20261216T0051ET.parquet",
    "ftn": "ftn_charting_2026_pulled_20261216T0641Z.parquet",
    "snaps": "snaps_2026_pulled_20261215T1217Z.parquet",
    "roster": "roster_weekly_2026_pulled_20261215T1956Z.parquet",
    "depth": "depth_charts_2026.parquet",
    "injuries": "injuries/injuries_2026_pulled_20261216T0350Z.parquet",
    "ngs": "charting/ngs_receiving_pulled_20261210T0509Z.parquet",
    "pfr_rec": "pfr_advstats/advstats_week_rec_2026_pulled_20261214T0658Z.parquet",
    "pfr_rush": "pfr_advstats/advstats_week_rush_2026_pulled_20261214T0658Z.parquet",
    "pfr_def": "pfr_advstats/advstats_week_def_2026_pulled_20261214T0658Z.parquet",
    "pfr_map": "pfr_advstats/pfr_gsis_map.csv",
    "games": "games_2026_pulled_20261216T0503Z.csv",
}
HIST_ROUTES = os.path.join(ROOT, "analysis", "receiver_breakdown", "history_route_coverage_2023_25.csv")

PBP_COLS = ["game_id", "play_id", "week", "posteam", "defteam", "play_type", "pass_attempt", "rush_attempt", "sack",
            "qb_scramble", "two_point_attempt", "complete_pass", "receiver_player_id", "receiver_player_name",
            "passer_player_id", "passer_player_name", "rusher_player_id", "rusher_player_name", "air_yards",
            "yards_after_catch", "xyac_mean_yardage", "receiving_yards", "rushing_yards", "pass_location",
            "run_location", "run_gap", "down", "ydstogo", "yardline_100", "score_differential", "qtr",
            "first_down", "pass_touchdown", "rush_touchdown", "qb_hit", "interception"]
FTN_COLS = ["nflverse_game_id", "nflverse_play_id", "n_defense_box", "is_motion", "is_play_action", "is_screen_pass",
            "is_qb_out_of_pocket", "is_throw_away", "read_thrown", "is_catchable_ball", "is_contested_ball",
            "is_created_reception", "is_drop", "n_blitzers"]


def load_sources(nv: str = NV) -> dict:
    p = lambda k: os.path.join(nv, SOURCES[k])
    pbp = pd.read_parquet(p("pbp"), columns=PBP_COLS)
    pbp = pbp[(pbp.two_point_attempt.fillna(0) == 0) & pbp.play_type.isin(["pass", "run"])].copy()
    ftn = pd.read_parquet(p("ftn"), columns=FTN_COLS).rename(columns={"nflverse_game_id": "game_id",
                                                                      "nflverse_play_id": "play_id"})
    ftn["play_id"] = pd.to_numeric(ftn.play_id, errors="coerce")
    pbp["play_id"] = pd.to_numeric(pbp.play_id, errors="coerce")
    pbp = pbp.merge(ftn.drop_duplicates(["game_id", "play_id"]), on=["game_id", "play_id"], how="left")
    rw = pd.read_parquet(p("roster"))
    snaps = pd.read_parquet(p("snaps"))
    pmap = pd.read_csv(p("pfr_map")).dropna(subset=["pfr_id", "gsis_id"]).drop_duplicates("pfr_id")
    pf2g = dict(zip(pmap.pfr_id, pmap.gsis_id))
    pf2g.update({k: v for k, v in zip(rw.pfr_id, rw.gsis_id) if isinstance(k, str) and isinstance(v, str)})
    snaps["gsis_id"] = snaps.pfr_player_id.map(pf2g)
    out = {"pbp": pbp, "roster": rw, "snaps": snaps, "pf2g": pf2g,
           "injuries": pd.read_parquet(p("injuries")),
           "ngs": pd.read_parquet(p("ngs")),
           "pfr_rec": pd.read_parquet(p("pfr_rec")), "pfr_rush": pd.read_parquet(p("pfr_rush")),
           "pfr_def": pd.read_parquet(p("pfr_def")), "games": pd.read_csv(p("games")),
           "depth": pd.read_parquet(p("depth"))}
    for k in ("pfr_rec", "pfr_rush", "pfr_def"):
        out[k]["gsis_id"] = out[k].pfr_player_id.map(pf2g)
    n = out["ngs"]
    out["ngs"] = n[(n.season == SEASON) & (n.week > 0) & (n.season_type == "REG")]
    out["hist_routes"] = pd.read_csv(HIST_ROUTES) if os.path.exists(HIST_ROUTES) else pd.DataFrame()
    return out


def positions(rw: pd.DataFrame) -> pd.Series:
    return rw.dropna(subset=["gsis_id"]).groupby("gsis_id").position.agg(lambda s: s.mode().iat[0])


def names(rw: pd.DataFrame) -> pd.Series:
    return rw.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id", keep="last").set_index("gsis_id").full_name


# ------------------------------------------------------------------ per player-game table
def player_games(S: dict) -> pd.DataFrame:
    """One row per player-game (offensive skill players) with counts; only same-game information."""
    p = S["pbp"].copy()
    p["air"] = pd.to_numeric(p["air_yards"], errors="coerce")
    tgt = p[(p.pass_attempt == 1) & (p.sack.fillna(0) == 0) & p.receiver_player_id.notna()].copy()
    rt = tgt.read_thrown.astype("string")
    b = lambda s: s.fillna(False).astype(bool).astype(int)
    tgt = tgt.assign(
        tgt=1, rec=tgt.complete_pass.fillna(0), rec_yds=tgt.receiving_yards.fillna(0).where(tgt.complete_pass == 1, 0),
        air_t=tgt.air.fillna(0), deep=(tgt.air >= 20).astype(int), inter=((tgt.air >= 10) & (tgt.air < 20)).astype(int),
        short=((tgt.air >= 0) & (tgt.air < 10)).astype(int), behind=(tgt.air < 0).astype(int),
        sh_int=((tgt.air >= 0) & (tgt.air < 15)).astype(int),
        yac=tgt.yards_after_catch.fillna(0).where(tgt.complete_pass == 1, 0),
        xyac=pd.to_numeric(tgt.xyac_mean_yardage, errors="coerce").where(tgt.complete_pass == 1),
        catchable=b(tgt.is_catchable_ball), ftn_seen=tgt.is_catchable_ball.notna().astype(int),
        contested=b(tgt.is_contested_ball),
        contested_rec=(tgt.is_contested_ball.fillna(False).astype(bool) & (tgt.complete_pass == 1)).astype(int),
        screen=b(tgt.is_screen_pass), motion=b(tgt.is_motion), pa=b(tgt.is_play_action), drop=b(tgt.is_drop),
        first_read=(rt == "1").fillna(False).astype(int), designed=(rt == "DES").fillna(False).astype(int),
        checkdown=(rt == "CHK").fillna(False).astype(int),
        blitz_t=(pd.to_numeric(tgt.n_blitzers, errors="coerce") > 0).astype(int),
        pressure_t=(tgt.is_qb_out_of_pocket.fillna(False).astype(bool) | (tgt.qb_hit.fillna(0) == 1)).astype(int),
        third=(tgt.down >= 3).astype(int), fd_t=tgt.first_down.fillna(0),
        rz_t=(tgt.yardline_100 <= 20).astype(int), ez_t=(tgt.air >= tgt.yardline_100).astype(int),
        left=(tgt.pass_location == "left").astype(int), middle=(tgt.pass_location == "middle").astype(int),
        right=(tgt.pass_location == "right").astype(int),
        mid_10p=((tgt.pass_location == "middle") & (tgt.air >= 10)).astype(int),
        expl_rec=((tgt.complete_pass == 1) & (tgt.receiving_yards >= 20)).astype(int),
        expl_rec_yds=tgt.receiving_yards.fillna(0).where((tgt.complete_pass == 1) & (tgt.receiving_yards >= 20), 0),
        rec_td=tgt.pass_touchdown.fillna(0))
    tgt["yac_minus_x"] = (tgt.yac - tgt.xyac).where(tgt.xyac.notna())
    tgt["xyac_n"] = tgt.xyac.notna().astype(int)
    tcols = ["tgt", "rec", "rec_yds", "air_t", "deep", "inter", "short", "behind", "sh_int", "yac", "catchable",
             "ftn_seen", "contested", "contested_rec", "screen", "motion", "pa", "drop", "first_read", "designed",
             "checkdown", "blitz_t", "pressure_t", "third", "fd_t", "rz_t", "ez_t", "left", "middle", "right",
             "mid_10p", "expl_rec", "expl_rec_yds", "rec_td", "yac_minus_x", "xyac_n"]
    rec_pg = tgt.groupby(["game_id", "week", "posteam", "defteam", "receiver_player_id"])[tcols].sum().reset_index()
    rec_pg = rec_pg.rename(columns={"receiver_player_id": "player_id", "posteam": "team", "defteam": "opp"})

    ru = p[(p.rush_attempt == 1) & (p.qb_scramble.fillna(0) == 0) & p.rusher_player_id.notna()].copy()
    y = ru.rushing_yards.fillna(0)
    box = pd.to_numeric(ru.n_defense_box, errors="coerce")
    ru = ru.assign(car=1, rush_yds=y, r10=(y >= 10).astype(int), r15=(y >= 15).astype(int), r20=(y >= 20).astype(int),
                   stuff=(y <= 0).astype(int), y15=y.where(y >= 15, 0),
                   sy=((ru.ydstogo <= 2) & (ru.down >= 3)).astype(int),
                   sy_conv=((ru.ydstogo <= 2) & (ru.down >= 3) & (ru.first_down == 1)).astype(int),
                   gl=(ru.yardline_100 <= 5).astype(int), mid_run=(ru.run_location == "middle").astype(int),
                   box_n=box.notna().astype(int), box_sum=box.fillna(0),
                   light=(box <= 6).astype(int), heavy=(box >= 8).astype(int),
                   light_yds=y.where(box <= 6, 0), heavy_yds=y.where(box >= 8, 0),
                   q4_lead=((ru.qtr >= 4) & (ru.score_differential >= 8)).astype(int),
                   lead_c=(ru.score_differential >= 7).astype(int), trail_c=(ru.score_differential <= -7).astype(int),
                   third_c=(ru.down >= 3).astype(int), rush_td=ru.rush_touchdown.fillna(0))
    rcols = ["car", "rush_yds", "r10", "r15", "r20", "stuff", "y15", "sy", "sy_conv", "gl", "mid_run", "box_n",
             "box_sum", "light", "heavy", "light_yds", "heavy_yds", "q4_lead", "lead_c", "trail_c", "third_c", "rush_td"]
    rush_pg = ru.groupby(["game_id", "week", "posteam", "defteam", "rusher_player_id"])[rcols].sum().reset_index()
    rush_pg = rush_pg.rename(columns={"rusher_player_id": "player_id", "posteam": "team", "defteam": "opp"})
    pg = rec_pg.merge(rush_pg, on=["game_id", "week", "team", "opp", "player_id"], how="outer")
    fill = [c for c in tcols + rcols if c != "yac_minus_x"]
    pg[fill] = pg[fill].fillna(0)
    pg["yac_minus_x"] = pg.yac_minus_x.fillna(0)

    tm_t = tgt.groupby(["game_id", "posteam"]).agg(team_tgt=("tgt", "sum"), team_air=("air_t", "sum"),
                                                   team_third_t=("third", "sum"), team_rz_t=("rz_t", "sum"),
                                                   team_ez_t=("ez_t", "sum"), team_fr_t=("first_read", "sum"))
    drop = p[(p.pass_attempt == 1) | (p.qb_scramble.fillna(0) == 1)].groupby(["game_id", "posteam"]).size()
    tm_r = ru.groupby(["game_id", "posteam"]).agg(team_car=("car", "sum"), team_sy=("sy", "sum"),
                                                  team_gl=("gl", "sum"), team_q4_lead=("q4_lead", "sum"),
                                                  team_lead_c=("lead_c", "sum"), team_trail_c=("trail_c", "sum"))
    tm = tm_t.join(tm_r, how="outer").join(drop.rename("team_dropbacks"), how="outer").fillna(0).reset_index()
    tm = tm.rename(columns={"posteam": "team"})
    pg = pg.merge(tm, on=["game_id", "team"], how="left")

    pos = positions(S["roster"])
    pg["pos"] = pg.player_id.map(pos)
    sn = S["snaps"].dropna(subset=["gsis_id"])[["game_id", "gsis_id", "offense_pct", "offense_snaps"]]
    sn = sn.rename(columns={"gsis_id": "player_id"}).drop_duplicates(["game_id", "player_id"])
    pg = pg.merge(sn, on=["game_id", "player_id"], how="left")
    pg["offense_snaps"] = pg.offense_snaps.fillna(0)
    pr = S["pfr_rec"].dropna(subset=["gsis_id"])[["game_id", "gsis_id", "receiving_broken_tackles", "receiving_drop"]]
    pu = S["pfr_rush"].dropna(subset=["gsis_id"])[["game_id", "gsis_id", "rushing_yards_before_contact",
                                                    "rushing_yards_after_contact", "rushing_broken_tackles"]]
    pr = pr.rename(columns={"gsis_id": "player_id"}).drop_duplicates(["game_id", "player_id"])
    pu = pu.rename(columns={"gsis_id": "player_id"}).drop_duplicates(["game_id", "player_id"])
    pg = pg.merge(pr, on=["game_id", "player_id"], how="left").merge(pu, on=["game_id", "player_id"], how="left")
    for c in ("receiving_broken_tackles", "receiving_drop", "rushing_yards_before_contact",
              "rushing_yards_after_contact", "rushing_broken_tackles"):
        pg[c + "_n"] = pg[c].notna().astype(int) * (pg.car if c.startswith("rushing") else pg.rec)
        pg[c] = pg[c].fillna(0)
    rbm = pg.pos.eq("RB")
    pg["rb_third_touch"] = (pg.third + pg.third_c) * rbm
    t2 = pg[rbm].groupby(["game_id", "team"]).agg(team_rb_tgt=("tgt", "sum"), team_rb_third=("rb_third_touch", "sum"))
    pg = pg.merge(t2.reset_index(), on=["game_id", "team"], how="left")
    pg[["team_rb_tgt", "team_rb_third"]] = pg[["team_rb_tgt", "team_rb_third"]].fillna(0)
    pg["ppr"] = pg.rec + 0.1 * (pg.rec_yds + pg.rush_yds) + 6 * (pg.rec_td + pg.rush_td)
    pg["scrimmage"] = pg.rec_yds + pg.rush_yds
    pg["breakout"] = np.where(pg.pos.isin(["WR", "TE"]), (pg.rec_yds > 110) | (pg.ppr > 22),
                              ((pg.scrimmage > 130) & ((pg.rec_td + pg.rush_td) >= 1)) | (pg.ppr > 22)).astype(int)
    pg["lr"] = pg.left + pg.right
    return pg


# ------------------------------------------------------------------ metric definitions
# name: (numerator, denominator, shrink k). Shares use team totals from games the player played.
METRICS = {
    "tgt_share": ("tgt", "team_tgt", 40), "air_share": ("air_t", "team_air", 300),
    "adot": ("air_t", "tgt", 15), "deep_rate": ("deep", "tgt", 20), "inter_rate": ("inter", "tgt", 20),
    "sh_int_rate": ("sh_int", "tgt", 20), "behind_rate": ("behind", "tgt", 20),
    "expl_per_tgt": ("expl_rec", "tgt", 30), "catch_on_catchable": ("rec", "catchable", 20),
    "catchable_rate": ("catchable", "ftn_seen", 20), "third_share": ("third", "team_third_t", 15),
    "fd_per_tgt": ("fd_t", "tgt", 20), "first_read_share": ("first_read", "team_fr_t", 20),
    "yac_per_rec": ("yac", "rec", 15), "yacoe_per_rec": ("yac_minus_x", "xyac_n", 15),
    "screen_rate": ("screen", "tgt", 20), "motion_rate": ("motion", "tgt", 20),
    "bt_per_rec": ("receiving_broken_tackles", "receiving_broken_tackles_n", 25),
    "contested_rate": ("contested", "ftn_seen", 25), "contested_catch": ("contested_rec", "contested", 8),
    "boundary_dir_rate": ("lr", "tgt", 20), "rz_share": ("rz_t", "team_rz_t", 10), "ez_share": ("ez_t", "team_ez_t", 6),
    "td_per_tgt": ("rec_td", "tgt", 40), "designed_rate": ("designed", "tgt", 20), "pa_rate": ("pa", "tgt", 20),
    "mid10_rate": ("mid_10p", "tgt", 20), "checkdown_rate": ("checkdown", "tgt", 20),
    "blitz_tgt_rate": ("blitz_t", "tgt", 20), "pressure_tgt_rate": ("pressure_t", "tgt", 20),
    "ypt": ("rec_yds", "tgt", 20), "tgt_per_snap": ("tgt", "offense_snaps", 60),
    "carry_share": ("car", "team_car", 30), "sy_share": ("sy", "team_sy", 5), "sy_conv": ("sy_conv", "sy", 6),
    "gl_share": ("gl", "team_gl", 5),
    "yaco_per_att": ("rushing_yards_after_contact", "rushing_yards_after_contact_n", 30),
    "ybc_per_att": ("rushing_yards_before_contact", "rushing_yards_before_contact_n", 30),
    "rbt_per_att": ("rushing_broken_tackles", "rushing_broken_tackles_n", 40), "mid_run_rate": ("mid_run", "car", 20),
    "r10_rate": ("r10", "car", 30), "r15_rate": ("r15", "car", 30), "r20_rate": ("r20", "car", 30),
    "stuff_rate": ("stuff", "car", 30), "expl_yd_share": ("y15", "rush_yds", 60), "ypc": ("rush_yds", "car", 30),
    "rb_tgt_share": ("tgt", "team_rb_tgt", 15), "rb_third_share": ("rb_third_touch", "team_rb_third", 10),
    "q4_lead_share": ("q4_lead", "team_q4_lead", 6), "lead_carry_share": ("lead_c", "team_lead_c", 10),
    "trail_carry_share": ("trail_c", "team_trail_c", 10), "box_avg": ("box_sum", "box_n", 20),
    "light_box_rate": ("light", "box_n", 20), "ypc_light": ("light_yds", "light", 15), "ypc_heavy": ("heavy_yds", "heavy", 10),
}
NAN_WHEN_NO_DEN = {"yacoe_per_rec", "contested_catch", "sy_conv", "ypc_light", "ypc_heavy", "box_avg", "light_box_rate",
                   "yaco_per_att", "ybc_per_att", "rbt_per_att", "bt_per_rec", "catch_on_catchable"}

# archetype -> (positions, [(metric, weight; negative = lower is better)], evidence column, min evidence)
ARCHETYPES = {
    "deep_threat": (("WR",), [("deep_rate", 1), ("adot", 1), ("air_share", 1), ("expl_per_tgt", 1), ("catchable_rate", 0.5)], "tgt", 15),
    "possession": (("WR",), [("sh_int_rate", 1), ("third_share", 1), ("fd_per_tgt", 1), ("catch_on_catchable", 1),
                             ("tgt_consistency", 1), ("first_read_share", 1)], "tgt", 15),
    "yac": (("WR", "TE"), [("yac_per_rec", 1), ("yacoe_per_rec", 1), ("screen_rate", 1), ("behind_rate", 1),
                          ("bt_per_rec", 1), ("motion_rate", 0.5)], "rec", 10),
    "contested": (("WR",), [("contested_rate", 1), ("contested_catch", 1), ("ez_share", 0.5), ("boundary_dir_rate", 0.5)], "tgt", 20),
    "red_zone": (("WR", "TE"), [("rz_share", 1), ("ez_share", 1), ("td_per_tgt", 1), ("contested_rate", 0.5)], "tgt", 15),
    "designed_touch": (("WR",), [("designed_rate", 1), ("screen_rate", 1), ("behind_rate", 1), ("motion_rate", 0.5)], "tgt", 15),
    "intermediate_technician": (("WR",), [("inter_rate", 1), ("fd_per_tgt", 1), ("catch_on_catchable", 1), ("adot_mid", 1)], "tgt", 15),
    "primary_volume": (("WR", "TE"), [("tgt_share", 1), ("first_read_share", 1), ("snap_pct", 0.5), ("air_share", 0.5)], "tgt", 10),
    "vertical_seam_dest": (("TE",), [("mid10_rate", 1), ("adot", 1), ("air_share", 1), ("expl_per_tgt", 1)], "tgt", 12),
    "possession_safety_valve": (("TE",), [("sh_int_rate", 1), ("third_share", 1), ("catch_on_catchable", 1),
                                          ("pressure_tgt_rate", 1), ("checkdown_rate", 0.5), ("blitz_tgt_rate", 0.5)], "tgt", 12),
    "blocking_first_proxy": (("TE",), [("snap_pct", 0.5), ("tgt_per_snap", -1.5), ("pa_rate", 0.25)], "games", 3),
    "power": (("RB",), [("sy_share", 1), ("sy_conv", 1), ("gl_share", 1), ("yaco_per_att", 1), ("rbt_per_att", 1),
                       ("mid_run_rate", 0.5)], "car", 25),
    "explosive": (("RB",), [("r10_rate", 1), ("r15_rate", 1), ("r20_rate", 1), ("stuff_rate", -1), ("expl_yd_share", 0.5)], "car", 25),
    "receiving_back": (("RB",), [("tgt_per_snap", 1), ("tgt_share", 1), ("rb_tgt_share", 1), ("ypt", 0.5),
                                 ("screen_rate", 0.5), ("checkdown_rate", 0.5)], "tgt", 10),
    "three_down_workhorse": (("RB",), [("carry_share", 1), ("snap_pct", 1), ("rb_third_share", 1), ("tgt_share", 0.5),
                                       ("gl_share", 0.5), ("script_resilience", 1)], "opps", 30),
}
REL_K = {"tgt": 25, "rec": 20, "car": 40, "opps": 50, "games": 3}
NOT_CLASSIFIABLE = {
    "slot_separator": ("WR", "No 2026 pre-snap alignment source in repo (nflverse participation stops at 2025; no paid "
                             "PFF/NGS alignment). Middle-field target share is NOT used as slot proof. NGS avg separation "
                             "is shown as evidence only."),
    "boundary_possession": ("WR", "Needs verified outside alignment; pass_location is target direction, not alignment."),
    "versatile_multi_alignment": ("WR", "Needs alignment splits (outside/slot/inline/backfield); not available for 2026."),
    "inline_blocking_receiving": ("TE", "Inline vs detached alignment and blocking participation are not in any free 2026 "
                                        "source in repo; blocking_first_proxy uses snaps vs targets only."),
    "move_detached": ("TE", "No 2026 TE alignment or player-level motion data (FTN motion is play-level)."),
    "zone_runner": ("RB", "No blocking-concept charting (inside/outside zone, duo, power, counter). Run direction/gap is "
                          "not a blocking concept. Yards before contact per attempt is shown as evidence only."),
}
SITUATIONAL_RB = ["short_yardage_specialist", "goal_line_specialist", "passing_down_specialist", "change_of_pace",
                  "committee_back", "closing_game_runner"]


def _agg(pg: pd.DataFrame) -> pd.DataFrame:
    pg = pg.assign(games=1, opps=pg.tgt + pg.car)
    num = [c for c in pg.select_dtypes("number").columns if c not in ("week", "offense_pct")]
    a = pg.groupby("player_id")[num].sum()
    a["snap_pct"] = pg.groupby("player_id").offense_pct.mean()
    return a


def profile_asof(pg_all: pd.DataFrame, week: int, rw: pd.DataFrame | None = None, ngs: pd.DataFrame | None = None,
                 injuries: pd.DataFrame | None = None, hist: pd.DataFrame | None = None) -> pd.DataFrame:
    """Profiles as of the pregame of 'week', from player-games with week < 'week' only."""
    pg = pg_all[(pg_all.week < week) & pg_all.pos.isin(["WR", "TE", "RB"])].copy()
    if pg.empty:
        return pd.DataFrame()
    a = _agg(pg)
    srt = pg.sort_values("week")
    last = srt.groupby("player_id").tail(1).set_index("player_id")
    a["team"] = last.team
    a["pos"] = last.pos
    a["last_week_played"] = last.week
    r4 = srt.groupby("player_id").tail(4).groupby("player_id")[["tgt", "team_tgt", "car", "team_car"]].sum()
    a["tgt_share_l4"] = r4.tgt / r4.team_tgt.replace(0, np.nan)
    a["carry_share_l4"] = r4.car / r4.team_car.replace(0, np.nan)
    l6 = srt.groupby("player_id").tail(6).groupby("player_id").tgt
    cv = l6.std(ddof=0) / l6.mean().replace(0, np.nan)
    a["tgt_consistency"] = (1 - cv).where(l6.count() >= 3)
    a["rec_yds_median_g"] = pg.groupby("player_id").rec_yds.median()
    a["scrim_median_g"] = pg.groupby("player_id").scrimmage.median()
    a["breakouts_prior"] = pg.groupby("player_id").breakout.sum()
    a = a[(a.opps >= 10) | (a.snap_pct >= 0.25)].copy()           # real role, not depth-chart designation
    parts_ = []
    for posn, g in a.groupby("pos"):
        g = g.copy()
        for m, (n_, d_, k) in METRICS.items():
            pool = g[d_].sum()
            base = g[n_].sum() / pool if pool else np.nan
            v = (g[n_] + k * base) / (g[d_] + k)
            if m in NAN_WHEN_NO_DEN:
                v = v.where(g[d_] > 0)
            g[m] = v
        g["adot_mid"] = -(g.adot - 11.0).abs()          # peaks near 11 air yards (intermediate)
        if posn == "RB":
            lo = g[["lead_carry_share", "trail_carry_share"]].min(axis=1)
            hi = g[["lead_carry_share", "trail_carry_share"]].max(axis=1).replace(0, np.nan)
            g["script_resilience"] = (lo / hi) * g.carry_share.clip(upper=0.7) / 0.7
        parts_.append(g)
    a = pd.concat(parts_)
    keep = ["team", "pos", "games", "tgt", "rec", "car", "opps", "last_week_played", "snap_pct", "tgt_share_l4",
            "carry_share_l4", "rec_yds_median_g", "scrim_median_g", "breakouts_prior"]
    out = a[keep].copy()
    for m in list(METRICS) + ["tgt_consistency", "adot_mid", "script_resilience"]:
        if m in a:
            out[m] = a[m]
    for arch, (poss, feats, ev, mn) in ARCHETYPES.items():
        out[f"A_{arch}"] = np.nan
        out[f"A_{arch}_status"] = "not_applicable"
        for posn in poss:
            mask = a.pos == posn
            if not mask.any():
                continue
            g = a[mask]
            num, den = 0, 0
            for f, wgt in feats:
                if f not in g or g[f].notna().sum() < 5:
                    continue
                pct = g[f].rank(pct=True)
                pct = pct if wgt > 0 else 1 - pct
                num = num + (pct * abs(wgt)).fillna(0)
                den = den + pd.Series(abs(wgt), index=g.index).where(g[f].notna(), 0)
            if isinstance(den, int):
                continue
            raw = num / den.replace(0, np.nan)
            n = g[ev]
            rel = n / (n + REL_K[ev])
            score = 0.5 + (raw - 0.5) * rel                 # thin evidence shrinks toward 0.5 (no forced label)
            out.loc[mask, f"A_{arch}"] = score.round(3)
            out.loc[mask, f"A_{arch}_status"] = np.where(n < mn, "insufficient_evidence", np.where(
                score >= 0.65, "member", np.where(score >= 0.55, "partial", "non_member")))
    for arch, (posn, _why) in NOT_CLASSIFIABLE.items():
        out[f"A_{arch}"] = np.nan
        out[f"A_{arch}_status"] = np.where(out.pos == posn, "not_classifiable", "not_applicable")
    rb = out.pos == "RB"
    cs = out.carry_share.fillna(0)
    out["S_short_yardage_specialist"] = rb & (out.sy_share - cs >= 0.15) & (a.sy >= 5)
    out["S_goal_line_specialist"] = rb & (out.gl_share - cs >= 0.15) & (a.gl >= 4)
    out["S_passing_down_specialist"] = rb & (out.rb_third_share >= 0.5) & (cs < 0.4) & (a.games >= 3)
    rmed = out.loc[rb, "r10_rate"].median() if rb.any() else np.nan
    out["S_change_of_pace"] = rb & (cs >= 0.12) & (cs < 0.4) & (out.r10_rate > rmed) & (a.car >= 20)
    team_rb = out[rb].groupby("team").carry_share.apply(lambda s: int((s >= 0.25).sum()))
    out["S_committee_back"] = rb & cs.between(0.25, 0.6) & out.team.map(team_rb).fillna(0).ge(2)
    out["S_closing_game_runner"] = rb & (out.q4_lead_share - cs >= 0.15) & (a.q4_lead >= 5)
    g_ = a.games.replace(0, np.nan)
    out["tgt_pg"] = (a.tgt / g_).round(2)
    out["catchable_pg"] = (a.catchable / g_).round(2)
    out["rec_pg"] = (a.rec / g_).round(2)
    out["rec_yds_pg"] = (a.rec_yds / g_).round(1)
    out["air_prod_pg"] = ((a.rec_yds - a.yac) / g_).round(1)
    out["yac_prod_pg"] = (a.yac / g_).round(1)
    out["expl_rec_pg"] = (a.expl_rec / g_).round(2)
    out["rz_tgt_pg"] = (a.rz_t / g_).round(2)
    out["ez_tgt_pg"] = (a.ez_t / g_).round(2)
    out["car_pg"] = (a.car / g_).round(2)
    out["expl_yd_dependency"] = (a.expl_rec_yds / a.rec_yds.replace(0, np.nan)).round(3)
    acols = [c for c in out.columns if c.startswith("A_") and c.endswith("_status")]
    out["n_member_archetypes"] = (out[acols] == "member").sum(axis=1)
    rec_pos = out.pos.isin(["WR", "TE"])
    out["breakout_path"] = np.where(~rec_pos, "n/a", np.where(out.tgt < 15, "thin_sample", np.where(
        (out.expl_yd_dependency >= 0.45) & (out.rec_yds_median_g < 0.75 * (a.rec_yds / g_)),
        "single_explosive_dependent", np.where(out.n_member_archetypes >= 2, "multiple_repeatable_paths",
                                               "one_repeatable_path"))))
    if ngs is not None and len(ngs):
        n = ngs[ngs.week < week].copy()
        if len(n):
            n["w"] = n.targets.clip(lower=1)
            for c in ("avg_separation", "avg_cushion", "avg_yac_above_expectation"):
                n[c + "_w"] = n[c].fillna(0) * n.w
            gg = n.groupby("player_gsis_id")
            out["ngs_avg_separation"] = (gg.avg_separation_w.sum() / gg.w.sum()).round(2)
            out["ngs_avg_cushion"] = (gg.avg_cushion_w.sum() / gg.w.sum()).round(2)
            out["ngs_yac_above_exp"] = (gg.avg_yac_above_expectation_w.sum() / gg.w.sum()).round(2)
            out["ngs_weeks"] = gg.size()
    if injuries is not None and len(injuries):
        i = injuries[injuries.week == week].drop_duplicates("gsis_id", keep="last").set_index("gsis_id")
        out["own_report_status"] = out.index.map(i.report_status)
    if hist is not None and len(hist):
        h = hist.drop_duplicates("gsis_id").set_index("gsis_id")
        out["hist_2023_25_route_tree"] = out.index.map(h.route_tree_targeted)
        out["hist_2023_25_man_edge_ypt"] = out.index.map(h.man_edge_ypt)
        out["hist_2023_25_one_high_edge_ypt"] = out.index.map(h.one_high_edge_ypt)
    if rw is not None:
        out.insert(0, "player", out.index.map(names(rw)))
    out["role_change_tgt_share"] = (out.tgt_share_l4 - out.tgt_share).round(3)
    out["thin_reason"] = np.select(
        [out.pos.isin(["WR", "TE"]) & (out.tgt < 15), out.pos.eq("RB") & (out.opps < 25)],
        ["fewer than 15 targets before this week", "fewer than 25 carries+targets before this week"], "")
    out.insert(0, "asof_week", week)
    out["season"] = SEASON
    for k, v in FLAGS.items():
        out[k] = v
    out.index.name = "player_id"
    return out.reset_index()


# ------------------------------------------------------------------ opportunity migration
def migration_events(pg_all: pd.DataFrame, snaps: pd.DataFrame, upto_week: int, min_share=0.18) -> pd.DataFrame:
    """Team-games where a primary receiver (prior target share >= min_share over >= 3 prior games) did not play.
    Baseline shares use only earlier games in which the primary played; the event-game shares are the observed
    outcome. Shares on a team sum to 1, so redistribution is conserved by construction."""
    pg = pg_all[pg_all.week <= upto_week]
    s = snaps.dropna(subset=["gsis_id"])
    played = s[s.offense_snaps > 0].groupby("game_id").gsis_id.apply(set).to_dict()
    teamgames = pg.groupby(["team", "week", "game_id"]).agg(team_tgt=("team_tgt", "first"),
                                                          team_car=("team_car", "first")).reset_index()
    rows = []
    for team, tg in teamgames.groupby("team"):
        tpg = pg[pg.team == team]
        for _, r in tg.sort_values("week").iterrows():
            prior = tpg[tpg.week < r.week]
            if prior.week.nunique() < 3:
                continue
            tt = prior.groupby("game_id").team_tgt.first().sum()
            ps = prior.groupby("player_id").agg(tgt=("tgt", "sum"), games=("game_id", "nunique"), pos=("pos", "first"))
            ps["share"] = ps.tgt / tt
            prim = ps[(ps.share >= min_share) & (ps.games >= 3) & ps.pos.isin(["WR", "TE"])]
            here = played.get(r.game_id, set())
            if not here:
                continue
            for pid in prim.index:
                if pid in here:
                    continue
                base_games = prior[prior.player_id == pid].game_id.unique()
                bb = prior[prior.game_id.isin(base_games)]
                btt = bb.groupby("game_id").team_tgt.first().sum()
                bs = bb.groupby("player_id").tgt.sum() / btt
                ev = tpg[tpg.game_id == r.game_id]
                es = ev.groupby("player_id").tgt.sum() / max(r.team_tgt, 1)
                bpos = bb.drop_duplicates("player_id").set_index("player_id").pos
                order = bs.drop(pid, errors="ignore").sort_values(ascending=False)
                bucket = {}
                for lab, posn, first in (("WR", "WR", "WR2"), ("TE", "TE", "TE1"), ("RB", "RB", "RB1")):
                    ids = [x for x in order.index if bpos.get(x) == posn]
                    for i_, x in enumerate(ids):
                        if posn == "WR":
                            bucket[x] = "WR2" if i_ == 0 else ("WR3" if i_ == 1 else "WR4+")
                        else:
                            bucket[x] = first if i_ == 0 else f"{lab}2+"
                allp = (set(bs.index) | set(es.index)) - {pid}
                for x in allp:
                    rows.append({"team": team, "week": int(r.week), "game_id": r.game_id, "absent_primary": pid,
                                 "absent_base_share": round(float(prim.share[pid]), 4), "player_id": x,
                                 "bucket": bucket.get(x, "new_or_unlisted"),
                                 "base_share": float(bs.get(x, 0.0)), "event_share": float(es.get(x, 0.0)),
                                 "base_team_tgt_pg": float(btt / len(base_games)), "event_team_tgt": float(r.team_tgt),
                                 "base_team_car_pg": float(bb.groupby("game_id").team_car.first().mean()),
                                 "event_team_car": float(r.team_car)})
    d = pd.DataFrame(rows)
    if len(d):
        d["delta_share"] = d.event_share - d.base_share
        for k, v in FLAGS.items():
            d[k] = v
    return d


def migration_placebo(pg_all: pd.DataFrame, ev: pd.DataFrame, upto_week: int) -> dict:
    """Noise check: in team-games with NO absent primary, how big is the largest single-player target-share jump vs
    his prior baseline? Compared with the same statistic in absence games."""
    pg = pg_all[pg_all.week <= upto_week]
    evg = set(ev.game_id + "|" + ev.team) if len(ev) else set()
    mx = []
    for team, tpg in pg.groupby("team"):
        for gid, wk in tpg.groupby("game_id").week.first().items():
            if f"{gid}|{team}" in evg:
                continue
            prior = tpg[tpg.week < wk]
            if prior.week.nunique() < 3:
                continue
            bs = prior.groupby("player_id").tgt.sum() / prior.groupby("game_id").team_tgt.first().sum()
            g = tpg[tpg.game_id == gid]
            es = g.groupby("player_id").tgt.sum() / max(g.team_tgt.iloc[0], 1)
            d = es.sub(bs, fill_value=0)
            d = d[d.index.isin(es.index)]
            mx.append(float(d.max()) if len(d) else 0.0)
    mx = np.array(mx)
    ev_mx = ev.groupby(["game_id", "absent_primary"]).delta_share.max().values if len(ev) else np.array([])
    return {"placebo_team_games": int(len(mx)), "placebo_max_single_player_gain_median": round(float(np.median(mx)), 3),
            "absence_max_single_player_gain_median": round(float(np.median(ev_mx)), 3) if len(ev_mx) else None,
            "placebo_share_with_gain_ge_0_11": round(float((mx >= 0.11).mean()), 3),
            "absence_share_with_gain_ge_0_11": round(float((ev_mx >= 0.11).mean()), 3) if len(ev_mx) else None,
            "note": "Single-game target shares are noisy; compare absence-game gains with the placebo before reading "
                    "any one player's jump as a role change."}


def migration_summary(ev: pd.DataFrame) -> dict:
    if ev.empty:
        return {"events": 0}
    key = ["game_id", "absent_primary"]
    per = ev.groupby(key + ["bucket"]).delta_share.sum().unstack(fill_value=0)
    vac = ev.groupby(key).absent_base_share.first()
    frac = per.div(vac, axis=0)
    team = ev.groupby(key).agg(t0=("base_team_tgt_pg", "first"), t1=("event_team_tgt", "first"),
                               c0=("base_team_car_pg", "first"), c1=("event_team_car", "first"))
    top = ev.assign(f=ev.delta_share / ev.absent_base_share).groupby(key).f.max()
    return {"events": int(len(vac)), "mean_vacated_share": round(float(vac.mean()), 3),
            "share_of_vacated_by_bucket_mean": frac.mean().round(3).to_dict(),
            "share_of_vacated_by_bucket_median": frac.median().round(3).to_dict(),
            "events_where_one_player_absorbed_over_half": int((top > 0.5).sum()),
            "events_where_no_player_absorbed_over_a_third": int((top <= 1 / 3).sum()),
            "team_targets_delta_mean": round(float((team.t1 - team.t0).mean()), 2),
            "team_carries_delta_mean": round(float((team.c1 - team.c0).mean()), 2),
            "note": "Bucket fractions sum to ~1.0 of the vacated share because team target shares sum to 1 "
                    "(conservation). Event-game outcomes are observed history, usable only for weeks after the events."}


# ------------------------------------------------------------------ QB-specific target allocation
def _bool(s):
    return s.fillna(False).astype(bool)


def qb_allocation(S: dict, upto_week: int, min_qb_tgts=60) -> tuple[pd.DataFrame, pd.DataFrame]:
    p = S["pbp"]
    t = p[(p.week <= upto_week) & (p.pass_attempt == 1) & (p.sack.fillna(0) == 0) & p.receiver_player_id.notna()].copy()
    t = t[~_bool(t.is_throw_away)]
    air = pd.to_numeric(t.air_yards, errors="coerce")
    rt = t.read_thrown.astype("string")
    press = _bool(t.is_qb_out_of_pocket) | (t.qb_hit.fillna(0) == 1)
    sit = {"all": pd.Series(True, index=t.index), "third_down": t.down >= 3, "red_zone": t.yardline_100 <= 20,
           "short_lt10": air < 10, "intermediate_10_19": (air >= 10) & (air < 20), "deep_20p": air >= 20,
           "left": t.pass_location == "left", "middle": t.pass_location == "middle", "right": t.pass_location == "right",
           "blitz": pd.to_numeric(t.n_blitzers, errors="coerce") > 0, "pressure_proxy": press, "clean_proxy": ~press,
           "first_read": (rt == "1").fillna(False), "progression_2": (rt == "2").fillna(False),
           "designed": (rt == "DES").fillna(False), "checkdown": (rt == "CHK").fillna(False),
           "leading_7p": t.score_differential >= 7, "trailing_7p": t.score_differential <= -7,
           "catchable_only": _bool(t.is_catchable_ball)}
    sit = {k: v.reindex(t.index).fillna(False).astype(bool) for k, v in sit.items()}
    qn = t.groupby(["posteam", "passer_player_id"]).size()
    keep = qn[qn >= min_qb_tgts].index
    rname = t.groupby("receiver_player_id").receiver_player_name.first()
    rows = []
    for (team, qb) in keep:
        isq = (t.posteam == team) & (t.passer_player_id == qb)
        iso = (t.posteam == team) & (t.passer_player_id != qb)
        ist = t.posteam == team
        qname = t[isq].passer_player_name.iloc[0]
        for s, m in sit.items():
            qq, oo, tt = t[isq & m], t[iso & m], t[ist & m]
            if len(qq) == 0:
                continue
            sh = qq.receiver_player_id.value_counts() / len(qq)
            osh = oo.receiver_player_id.value_counts() / len(oo) if len(oo) >= 20 else None
            tsh = tt.receiver_player_id.value_counts() / len(tt)
            for rid, v in sh.items():
                if v < 0.05 and s != "all":
                    continue
                rows.append({"team": team, "qb_id": qb, "qb": qname, "situation": s,
                             "qb_targets_in_situation": len(qq), "receiver_id": rid, "receiver": rname.get(rid),
                             "share_with_qb": round(float(v), 4), "team_share_all_qbs": round(float(tsh.get(rid, 0)), 4),
                             "share_with_other_qbs": None if osh is None else round(float(osh.get(rid, 0)), 4),
                             "qb_pref_vs_other_qbs": None if osh is None else round(float(v - osh.get(rid, 0)), 4),
                             "situation_vs_qb_overall": None, **FLAGS})
    alloc = pd.DataFrame(rows)
    if len(alloc):
        base = alloc[alloc.situation == "all"][["team", "qb_id", "receiver_id", "share_with_qb"]].rename(
            columns={"share_with_qb": "_base"})
        alloc = alloc.drop(columns=["situation_vs_qb_overall"]).merge(base, on=["team", "qb_id", "receiver_id"], how="left")
        alloc["situation_vs_qb_overall"] = (alloc.share_with_qb - alloc._base).round(4)
        alloc = alloc.drop(columns=["_base"])
    rk = []
    for team, g in alloc[alloc.situation == "all"].groupby("team"):
        if g.qb_id.nunique() < 2:
            continue
        piv = g.pivot_table(index="receiver", columns="qb", values="share_with_qb").fillna(0)
        piv = piv[piv.max(axis=1) >= 0.08]
        cols = list(piv.columns)
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                a_, b_ = piv[cols[i]], piv[cols[j]]
                rk.append({"team": team, "qb_a": cols[i], "qb_b": cols[j], "n_receivers": len(piv),
                           "spearman_share": round(float(a_.rank().corr(b_.rank())), 3),
                           "top_receiver_with_a": a_.idxmax(), "top_receiver_with_b": b_.idxmax(),
                           "top_changed": bool(a_.idxmax() != b_.idxmax()),
                           "biggest_riser_with_b": (b_ - a_).idxmax(), "riser_delta": round(float((b_ - a_).max()), 3)})
    return alloc, pd.DataFrame(rk)


def failure_attribution(S: dict, upto_week: int) -> pd.DataFrame:
    """Unsuccessful (incomplete) targets split with FTN charting: receiver drop; not catchable per FTN (mostly QB
    delivery, but FTN's strict catchable flag also covers some defended/contested balls, so this is NOT pure QB
    fault); defense execution (catchable, not dropped, incomplete); pressure proxy on the play (QB hit or out of
    pocket) is an overlapping tag, not a separate bucket. Throw-aways excluded."""
    p = S["pbp"]
    t = p[(p.week <= upto_week) & (p.pass_attempt == 1) & (p.sack.fillna(0) == 0) & p.receiver_player_id.notna()
          & p.is_catchable_ball.notna()].copy()
    t = t[~_bool(t.is_throw_away)]
    t["cat"] = _bool(t.is_catchable_ball).astype(int)
    inc = t[t.complete_pass == 0].copy()
    drop = _bool(inc.is_drop)
    unc = ~_bool(inc.is_catchable_ball)
    inc["receiver_drop"] = drop.astype(int)
    inc["not_catchable_per_ftn"] = (unc & ~drop).astype(int)
    inc["defense_catchable_incomplete"] = (~unc & ~drop).astype(int)
    inc["under_pressure_proxy"] = (_bool(inc.is_qb_out_of_pocket) | (inc.qb_hit.fillna(0) == 1)).astype(int)
    inc["interception"] = inc.interception.fillna(0)
    key = ["posteam", "receiver_player_id"]
    g = inc.groupby(key).agg(receiver=("receiver_player_name", "first"), unsuccessful=("play_id", "size"),
                             receiver_drop=("receiver_drop", "sum"), not_catchable_per_ftn=("not_catchable_per_ftn", "sum"),
                             defense_catchable_incomplete=("defense_catchable_incomplete", "sum"),
                             under_pressure_proxy=("under_pressure_proxy", "sum"), interceptions=("interception", "sum"))
    g = g.join(t.groupby(key).size().rename("targets_charted")).join(t.groupby(key).cat.sum().rename("catchable_targets"))
    g = g.reset_index().rename(columns={"posteam": "team", "receiver_player_id": "player_id"})
    for k, v in FLAGS.items():
        g[k] = v
    return g


# ------------------------------------------------------------------ TE / RB defensive allowances
def defense_allowances(pg_all: pd.DataFrame, week: int) -> pd.DataFrame:
    pg = pg_all[pg_all.week < week]
    gpo = pg.groupby("opp").game_id.nunique()
    te = pg[pg.pos == "TE"].groupby("opp").agg(te_tgt=("tgt", "sum"), te_rec=("rec", "sum"), te_yds=("rec_yds", "sum"),
                                              te_mid10=("mid_10p", "sum"), te_rz=("rz_t", "sum"),
                                              te_pressure_t=("pressure_t", "sum"), te_expl=("expl_rec", "sum"))
    te["games"] = gpo
    te["te_tgt_pg"] = te.te_tgt / te.games
    te["te_yds_pg"] = te.te_yds / te.games
    te["te_ypt"] = te.te_yds / te.te_tgt.replace(0, np.nan)
    te["te_mid10_share"] = te.te_mid10 / te.te_tgt.replace(0, np.nan)
    te["te_rz_tgt_pg"] = te.te_rz / te.games
    te["te_pressure_tgt_share"] = te.te_pressure_t / te.te_tgt.replace(0, np.nan)
    rb = pg[pg.pos == "RB"].groupby("opp").agg(rb_car=("car", "sum"), rb_ryds=("rush_yds", "sum"), rb_stuff=("stuff", "sum"),
                                              rb_r10=("r10", "sum"), rb_box_sum=("box_sum", "sum"), rb_box_n=("box_n", "sum"),
                                              rb_ybc=("rushing_yards_before_contact", "sum"),
                                              rb_ybc_n=("rushing_yards_before_contact_n", "sum"),
                                              rb_tgt=("tgt", "sum"), rb_recyds=("rec_yds", "sum"))
    rb["rb_ypc_allowed"] = rb.rb_ryds / rb.rb_car
    rb["rb_stuff_rate_forced"] = rb.rb_stuff / rb.rb_car
    rb["rb_10p_rate_allowed"] = rb.rb_r10 / rb.rb_car
    rb["rb_box_avg_used"] = rb.rb_box_sum / rb.rb_box_n.replace(0, np.nan)
    rb["rb_ybc_allowed"] = rb.rb_ybc / rb.rb_ybc_n.replace(0, np.nan)
    rb["rb_tgt_pg_allowed"] = rb.rb_tgt / gpo
    out = te.join(rb, how="outer")
    out.insert(0, "asof_week", week)
    for k, v in FLAGS.items():
        out[k] = v
    out.index.name = "defteam"
    return out.reset_index()


# ------------------------------------------------------------------ Defensive Injury Intelligence 2.0
RESP_BENEFICIARIES = {   # pre-registered mapping (not fitted): responsibility -> offensive archetypes that could benefit
    "boundary_cb": [("WR", "deep_threat"), ("WR", "contested"), ("WR", "primary_volume")],
    "nickel_cb": [("WR", "possession"), ("WR", "yac"), ("WR", "intermediate_technician"), ("TE", "possession_safety_valve")],
    "deep_safety": [("WR", "deep_threat"), ("TE", "vertical_seam_dest")],
    "box_safety": [("TE", "possession_safety_valve"), ("TE", "vertical_seam_dest"), ("RB", "receiving_back")],
    "coverage_lb": [("TE", "possession_safety_valve"), ("TE", "yac"), ("RB", "receiving_back")],
    "run_stop_lb": [("RB", "power"), ("RB", "three_down_workhorse")],
    "interior_dt": [("RB", "power"), ("RB", "explosive")],
    "edge": [("RB", "explosive"), ("WR", "deep_threat")],
    "primary_tackler": [("RB", "explosive"), ("WR", "yac"), ("TE", "yac")],
}
QB_SUPPORT = {("WR", "deep_threat"): "deep_rate", ("TE", "vertical_seam_dest"): "mid10_rate",
              ("RB", "receiving_back"): "rb_tgt_rate", ("TE", "possession_safety_valve"): "short_rate",
              ("WR", "possession"): "short_rate", ("WR", "intermediate_technician"): "inter_rate"}
COVERAGE_RESP = ("boundary_cb", "nickel_cb", "deep_safety", "box_safety", "coverage_lb")


def defender_roles(S: dict, week: int) -> pd.DataFrame:
    """Responsibility per defender as of 'week': prior-week snaps + PFR, the latest ESPN depth snapshot dated before the
    week's first game, and the weekly roster depth_chart_position. Labels are depth-chart/usage proxies, not charted
    alignment."""
    sn = S["snaps"]
    sn = sn[(sn.week < week) & (sn.defense_snaps > 0)].dropna(subset=["gsis_id"])
    if sn.empty:
        return pd.DataFrame()
    games = S["games"]
    first_day = games[games.week == week].gameday.min() if (games.week == week).any() else None
    rw = S["roster"]
    rwk = rw[rw.week <= week].sort_values("week").drop_duplicates("gsis_id", keep="last").set_index("gsis_id")
    dep = S["depth"]
    if first_day is not None:
        dep = dep[pd.to_datetime(dep.dt, utc=True) < pd.Timestamp(first_day, tz="UTC")]
    dep = dep[dep.pos_grp.astype(str).str.contains(" D", na=False) & (dep.pos_rank == 1)]
    if len(dep):
        dmax = dep.groupby("team").dt.transform("max")
        dep = dep[dep.dt == dmax].drop_duplicates("gsis_id", keep="last")
    dlab = dep.set_index("gsis_id").pos_abb if len(dep) else pd.Series(dtype=str)
    dsnap = dep.groupby("team").dt.max() if len(dep) else pd.Series(dtype=str)
    pdf = S["pfr_def"]
    pdf = pdf[pdf.week < week].dropna(subset=["gsis_id"])
    pcols = ["def_targets", "def_completions_allowed", "def_yards_allowed", "def_receiving_td_allowed", "def_pressures",
             "def_tackles_combined", "def_missed_tackles"]
    pdef = pdf.groupby("gsis_id")[pcols].sum()
    rows = []
    for team, g in sn.groupby("team"):
        w3 = sorted(g.week.unique())[-3:]
        g3 = g[g.week.isin(w3)]
        reg = g3.groupby("gsis_id").agg(pct_sum=("defense_pct", "sum"), name=("player", "last"), pos=("position", "last"))
        reg["pct"] = reg.pct_sum / len(w3)
        season = g.groupby("gsis_id").agg(def_snaps=("defense_snaps", "sum"), games=("game_id", "nunique"),
                                          name2=("player", "last"), pos2=("position", "last"))
        reg = season.join(reg, how="left")
        reg["name"] = reg.name.fillna(reg.name2)
        reg["pos"] = reg.pos.fillna(reg.pos2)
        reg["pct"] = reg.pct.fillna(0)
        reg = reg[reg.def_snaps >= 40].drop(columns=["name2", "pos2", "pct_sum"])
        reg = reg.join(pdef, how="left")
        reg[pcols] = reg[pcols].fillna(0)
        reg["team"] = team
        reg["depth_label"] = reg.index.map(dlab)
        reg["depth_snapshot_utc"] = dsnap.get(team)
        reg["roster_dc_pos"] = reg.index.map(rwk.depth_chart_position)
        rows.append(reg)
    d = pd.concat(rows)
    g_ = d.games.replace(0, np.nan)
    d["tgt_per_snap"] = d.def_targets / d.def_snaps
    d["tackles_pg"] = d.def_tackles_combined / g_
    d["pressures_pg"] = d.def_pressures / g_
    lg_ypt = d.def_yards_allowed.sum() / max(d.def_targets.sum(), 1)
    d["ypt_allowed_shrunk"] = (d.def_yards_allowed + 25 * lg_ypt) / (d.def_targets + 25)

    def resp(r):
        lab, rp, pos = str(r.depth_label), str(r.roster_dc_pos), str(r.pos)
        out = []
        if pos == "CB" or rp == "CB" or lab in ("LCB", "RCB", "NB"):
            out.append("nickel_cb" if lab == "NB" else "boundary_cb")
        if lab == "FS" or (rp == "FS" and lab != "SS"):
            out.append("deep_safety")
        if lab == "SS" or (rp == "SS" and lab != "FS"):
            out.append("box_safety")
        if pos in ("S", "FS", "SS", "DB") and not out:
            out.append("box_safety")
        if pos in ("LB", "ILB", "MLB") or rp in ("ILB", "MLB") or lab in ("WLB", "MLB", "LILB", "RILB"):
            out.append("coverage_lb" if r.tgt_per_snap >= 0.012 else "run_stop_lb")
        if pos in ("DT", "NT") or rp in ("DT", "NT") or lab in ("LDT", "RDT", "NT"):
            out.append("interior_dt")
        if pos in ("DE", "OLB") or rp in ("DE", "OLB") or lab in ("LDE", "RDE", "SLB"):
            if r.pressures_pg >= 1.5 or pos == "DE" or rp == "DE" or lab in ("LDE", "RDE"):
                out.append("edge")
            elif not any(x in out for x in ("coverage_lb", "run_stop_lb")):
                out.append("coverage_lb" if r.tgt_per_snap >= 0.012 else "run_stop_lb")
        return out or ["unclassified"]

    d["responsibilities"] = d.apply(resp, axis=1)
    top_t = d.reset_index().groupby("team").apply(lambda x: x.loc[x.tackles_pg.idxmax(), "gsis_id"], include_groups=False)
    d["primary_tackler"] = d.index.isin(set(top_t.values))
    d.loc[d.primary_tackler, "responsibilities"] = d.loc[d.primary_tackler, "responsibilities"].apply(
        lambda x: x + ["primary_tackler"])
    d["resp_source"] = np.where(d.depth_label.notna(), "espn_depth_label+roster+snaps+pfr", "roster_position+snaps+pfr")
    d.insert(0, "asof_week", week)
    d.index.name = "gsis_id"
    return d.reset_index()


def qb_tendencies(S: dict, week: int) -> pd.DataFrame:
    p = S["pbp"]
    t = p[(p.week < week) & (p.pass_attempt == 1) & (p.sack.fillna(0) == 0) & p.passer_player_id.notna()]
    pos = positions(S["roster"])
    air = pd.to_numeric(t.air_yards, errors="coerce")
    q = t.assign(deep=(air >= 20).astype(int), inter=((air >= 10) & (air < 20)).astype(int), short=(air < 10).astype(int),
                 mid10=((t.pass_location == "middle") & (air >= 10)).astype(int),
                 rbt=t.receiver_player_id.map(pos).eq("RB").astype(int)).groupby(["posteam", "passer_player_id"]).agg(
        att=("play_id", "size"), deep=("deep", "mean"), inter=("inter", "mean"), short=("short", "mean"),
        mid10=("mid10", "mean"), rbt=("rbt", "mean"))
    q = q[q.att >= 40].copy()
    for c, n in (("deep", "deep_rate"), ("inter", "inter_rate"), ("short", "short_rate"), ("mid10", "mid10_rate"),
                 ("rbt", "rb_tgt_rate")):
        q[n + "_pct"] = q[c].rank(pct=True)
    lw = t.groupby("posteam").week.max()
    t2 = t[t.week == t.posteam.map(lw)]
    starter = t2.groupby("posteam").passer_player_id.agg(lambda s: s.value_counts().index[0])
    q = q.reset_index()
    q["is_last_game_starter"] = [starter.get(a) == b for a, b in zip(q.posteam, q.passer_player_id)]
    return q


def def_injury_2(S: dict, prof: pd.DataFrame, week: int, reg_pct=0.5, arch_min=0.65) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Missing defenders (regulars >= reg_pct snaps over the defense's last 3 games, Out/Doubtful on the week's
    official report) -> responsibility, history, replacement, replacement quality, beneficiaries. A beneficiary is
    tagged only with archetype membership (score >= arch_min), sufficient opportunity and QB-tendency support."""
    roles = defender_roles(S, week)
    if roles.empty:
        return pd.DataFrame(), pd.DataFrame()
    inj = S["injuries"]
    inj = inj[(inj.week == week) & inj.report_status.isin(["Out", "Doubtful"])]
    status = inj.drop_duplicates("gsis_id", keep="last").set_index("gsis_id").report_status
    out_ids = set(status.index)
    qbt = qb_tendencies(S, week)
    sched = S["games"]
    sched = sched[(sched.week == week) & (sched.game_type == "REG")]
    miss_rows, ben_rows = [], []
    for _, gm in sched.iterrows():
        for dteam, oteam in ((gm.home_team, gm.away_team), (gm.away_team, gm.home_team)):
            dr = roles[roles.team == dteam]
            gone = dr[(dr.pct >= reg_pct) & dr.gsis_id.isin(out_ids)]
            off = prof[prof.team == oteam]
            qb = qbt[(qbt.posteam == oteam) & qbt.is_last_game_starter]
            for _, m in gone.iterrows():
                for resp in m.responsibilities:
                    same = dr[dr.responsibilities.apply(lambda x: resp in x) & ~dr.gsis_id.isin(out_ids)]
                    same = same.sort_values("def_snaps", ascending=False)
                    rep = same.iloc[0] if len(same) else None
                    if rep is None:
                        rq, note = np.nan, "no same-responsibility replacement with 40+ snaps found"
                    elif resp in COVERAGE_RESP:
                        rq = float(rep.ypt_allowed_shrunk - m.ypt_allowed_shrunk)
                        note = ("yards/target allowed, replacement minus starter, shrunk to league (+ = worse coverage)"
                                + ("; replacement has <10 targets so mostly league prior" if rep.def_targets < 10 else ""))
                    else:
                        rq = float(m.tackles_pg + m.pressures_pg - rep.tackles_pg - rep.pressures_pg)
                        note = "tackles+pressures per game, starter minus replacement (+ = drop-off)"
                    miss_rows.append({"week": week, "defteam": dteam, "offense": oteam, "defender": m["name"],
                                      "gsis_id": m.gsis_id, "report_status": status.get(m.gsis_id), "pos": m.pos,
                                      "responsibility": resp, "resp_source": m.resp_source, "depth_label": m.depth_label,
                                      "depth_snapshot_utc": m.depth_snapshot_utc,
                                      "snap_pct_last3": round(float(m.pct), 3), "targets_allowed": int(m.def_targets),
                                      "ypt_allowed_shrunk": round(float(m.ypt_allowed_shrunk), 2),
                                      "tackles_pg": round(float(m.tackles_pg), 2), "pressures_pg": round(float(m.pressures_pg), 2),
                                      "replacement": None if rep is None else rep["name"],
                                      "replacement_snap_pct_last3": None if rep is None else round(float(rep.pct), 3),
                                      "replacement_targets_allowed": None if rep is None else int(rep.def_targets),
                                      "replacement_quality_delta": None if not np.isfinite(rq) else round(rq, 2),
                                      "replacement_quality_note": note,
                                      "personnel_scheme_change": "unknown: no 2026 defensive personnel/coverage charting in repo",
                                      **FLAGS})
                    for posn, arch in RESP_BENEFICIARIES.get(resp, []):
                        col = f"A_{arch}"
                        c = off[off.pos == posn]
                        if col not in c or c.empty:
                            continue
                        sup = QB_SUPPORT.get((posn, arch))
                        qpct = float(qb[sup + "_pct"].iat[0]) if (sup and len(qb)) else np.nan
                        for _, pl in c.iterrows():
                            score = pl[col]
                            if not (np.isfinite(score) and score >= 0.6):
                                continue        # only near-members are listed (the full profile table has everyone)
                            ts = pl.tgt_share if np.isfinite(pl.tgt_share) else 0
                            cs = pl.carry_share if np.isfinite(pl.carry_share) else 0
                            opp_ok = (ts >= 0.15) if posn in ("WR", "TE") else ((ts >= 0.08) if arch == "receiving_back" else (cs >= 0.35))
                            reasons = []
                            if not (score >= arch_min and pl[col + "_status"] == "member"):
                                reasons.append("archetype below member threshold")
                            if not opp_ok:
                                reasons.append("insufficient opportunity")
                            if sup and np.isfinite(qpct) and qpct < 0.4:
                                reasons.append(f"QB {sup} percentile {qpct:.2f} < 0.40")
                            ben_rows.append({"week": week, "offense": oteam, "defteam": dteam, "defender": m["name"],
                                             "responsibility": resp, "player": pl.player, "player_id": pl.player_id,
                                             "pos": posn, "archetype": arch, "archetype_score": round(float(score), 3),
                                             "tgt_share": round(float(ts), 3), "carry_share": round(float(cs), 3),
                                             "qb_support_metric": sup, "qb_support_pct": None if not np.isfinite(qpct) else round(qpct, 2),
                                             "replacement_quality_delta": None if not np.isfinite(rq) else round(rq, 2),
                                             "tagged_beneficiary": not reasons, "not_tagged_reasons": "; ".join(reasons),
                                             **FLAGS})
    return pd.DataFrame(miss_rows), pd.DataFrame(ben_rows)
