"""Point-in-time "boom signal" features for the ceiling backtest rows.

Research only. For every (season, week) cutoff, features use plays from strictly
earlier weeks of the same season (weight 1) and the prior season (weight PRIOR_W).
Rates are shrunk toward the league mean with pseudo-counts (empirical Bayes).

Output: research/boom_signals_2026-12-02/features.parquet keyed by
(season, week, game_id, player_id).
"""
import os
import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HERE = os.path.dirname(os.path.abspath(__file__))
PBP = {
    2024: "data/historical/nflverse/play_by_play_2024.parquet",
    2025: "fixtures/week8/phase_walk/src/pbp25.parquet",
    2026: "data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet",
}
ROWS = "research/mnf_grade_2026-12-01/ceiling_rows.parquet"
GAMES = "data/historical/nflverse/games.csv"
PRIOR_W = 0.5
COLS = ["season", "week", "game_id", "season_type", "posteam", "defteam", "play_type", "pass_attempt",
        "rush_attempt", "sack", "qb_scramble", "receiver_player_id", "rusher_player_id", "air_yards",
        "yards_gained", "complete_pass", "yards_after_catch", "xyac_mean_yardage", "two_point_attempt"]


def load_pbp():
    out = []
    for s, rel in PBP.items():
        d = pd.read_parquet(os.path.join(REPO, rel), columns=COLS)
        d = d[(d.season_type == "REG") & (d.two_point_attempt.fillna(0) == 0)]
        out.append(d)
    return pd.concat(out, ignore_index=True)


def shrink(num, den, prior, k):
    return (num + prior * k) / (den + k)


def main():
    pbp = load_pbp()
    tg = pbp[(pbp.pass_attempt == 1) & pbp.receiver_player_id.notna() & (pbp.sack != 1)].copy()
    tg["ay"] = tg.air_yards.fillna(0)
    tg["deep"] = (tg.ay >= 20).astype(float)
    tg["expl"] = ((tg.complete_pass == 1) & (tg.yards_gained >= 20)).astype(float)
    tg["yds"] = np.where(tg.complete_pass == 1, tg.yards_gained, 0.0)
    tg["yacoe"] = np.where(tg.complete_pass == 1, tg.yards_after_catch - tg.xyac_mean_yardage, np.nan)
    tg["rec"] = tg.complete_pass.fillna(0)
    ru = pbp[(pbp.rush_attempt == 1) & pbp.rusher_player_id.notna() & (pbp.qb_scramble != 1)].copy()
    ru["b15"] = (ru.yards_gained >= 15).astype(float)
    ru["e10"] = (ru.yards_gained >= 10).astype(float)
    dropbacks = pbp[(pbp.pass_attempt == 1) | (pbp.sack == 1)].copy()
    dropbacks["pe20"] = (dropbacks.yards_gained >= 20).astype(float)

    # team per player-game (for env + share features)
    pteam = pd.concat([
        tg[["season", "week", "game_id", "receiver_player_id", "posteam"]].rename(columns={"receiver_player_id": "player_id"}),
        ru[["season", "week", "game_id", "rusher_player_id", "posteam"]].rename(columns={"rusher_player_id": "player_id"}),
    ]).drop_duplicates(["game_id", "player_id"])

    # per player-game receiving lines for share + volatility
    pg = tg.groupby(["season", "week", "game_id", "posteam", "receiver_player_id"]).agg(
        t=("ay", "size"), ay=("ay", "sum"), yds=("yds", "sum")).reset_index().rename(columns={"receiver_player_id": "player_id"})
    team_g = tg.groupby(["game_id", "posteam"]).agg(team_t=("ay", "size"), team_ay=("ay", "sum")).reset_index()
    pg = pg.merge(team_g, on=["game_id", "posteam"])
    rg = ru.groupby(["season", "week", "game_id", "posteam", "rusher_player_id"]).agg(
        c=("yards_gained", "size"), ryds=("yards_gained", "sum")).reset_index().rename(columns={"rusher_player_id": "player_id"})

    rows = pd.read_parquet(os.path.join(REPO, ROWS))
    games = pd.read_csv(os.path.join(REPO, GAMES))
    games = games[["game_id", "home_team", "away_team", "spread_line", "total_line"]]

    feats = []
    for (s, w), grp in rows.groupby(["season", "week"]):
        def window(df):
            m_cur = (df.season == s) & (df.week < w)
            m_pri = df.season == s - 1
            d = df[m_cur | m_pri].copy()
            d["wt"] = np.where(d.season == s, 1.0, PRIOR_W)
            return d

        T, R, D = window(tg), window(ru), window(dropbacks)
        # league priors
        lg_deep = np.average(T.deep, weights=T.wt)
        lg_expl = np.average(T.expl, weights=T.wt)
        lg_adot = np.average(T.ay, weights=T.wt)
        lg_b15 = np.average(R.b15, weights=R.wt)
        lg_e10 = np.average(R.e10, weights=R.wt)
        lg_pe20 = np.average(D.pe20, weights=D.wt)
        lg_rb10 = lg_e10
        Tw = T.assign(**{c: T[c] * T.wt for c in ["deep", "expl", "ay"]})
        P = Tw.groupby("receiver_player_id").agg(n=("wt", "sum"), deep=("deep", "sum"), expl=("expl", "sum"), ay=("ay", "sum"))
        yc = T.dropna(subset=["yacoe"]).assign(v=lambda x: x.yacoe * x.wt).groupby("receiver_player_id").agg(nr=("wt", "sum"), yv=("v", "sum"))
        P = P.join(yc, how="left").fillna({"nr": 0, "yv": 0})
        P["deep_rate"] = shrink(P.deep, P.n, lg_deep, 40)
        P["expl_per_tgt"] = shrink(P.expl, P.n, lg_expl, 60)
        P["adot"] = shrink(P.ay, P.n, lg_adot, 30)
        P["yacoe"] = shrink(P.yv, P.nr, 0.0, 40)
        Rw = R.assign(b15=R.b15 * R.wt, e10=R.e10 * R.wt)
        Q = Rw.groupby("rusher_player_id").agg(nc=("wt", "sum"), b15=("b15", "sum"), e10=("e10", "sum"))
        Q["breakaway"] = shrink(Q.b15, Q.nc, lg_b15, 80)
        Q["expl10"] = shrink(Q.e10, Q.nc, lg_e10, 60)
        Dw = D.assign(v=D.pe20 * D.wt)
        O1 = Dw.groupby("defteam").agg(nd=("wt", "sum"), v=("v", "sum"))
        O1["opp_pass_expl"] = shrink(O1.v, O1.nd, lg_pe20, 300)
        Rd = R.assign(v=R.e10 * R.wt, v2=R.b15 * R.wt).groupby("defteam").agg(nr=("wt", "sum"), v=("v", "sum"), v2=("v2", "sum"))
        Rd["opp_rush_expl"] = shrink(Rd.v, Rd.nr, lg_rb10, 200)
        Rd["opp_rush_b15"] = shrink(Rd.v2, Rd.nr, lg_b15, 300)
        # shares + volatility: last 8 player-games before cutoff (current season, then prior)
        pgw = pg[((pg.season == s) & (pg.week < w)) | (pg.season == s - 1)].sort_values(["season", "week"])
        last8 = pgw.groupby("player_id").tail(8).groupby("player_id").agg(
            g8=("t", "size"), tsh=("t", "sum"), tt=("team_t", "sum"), ays=("ay", "sum"), tay=("team_ay", "sum"),
            ymax=("yds", "max"), ysd=("yds", "std"), ymean=("yds", "mean"))
        last8["tgt_share"] = last8.tsh / last8.tt
        last8["ay_share"] = last8.ays / last8.tay.clip(lower=1)
        last8["wopr"] = 1.5 * last8.tgt_share + 0.7 * last8.ay_share
        last8["rec_cv"] = last8.ysd / last8.ymean.clip(lower=5)
        rgw = rg[((rg.season == s) & (rg.week < w)) | (rg.season == s - 1)].sort_values(["season", "week"])
        r8 = rgw.groupby("player_id").tail(8).groupby("player_id").agg(rsd=("ryds", "std"), rmean=("ryds", "mean"), cmean=("c", "mean"))
        r8["rush_cv"] = r8.rsd / r8.rmean.clip(lower=5)

        g = grp.copy()
        g = g.merge(pteam[["game_id", "player_id", "posteam"]], on=["game_id", "player_id"], how="left")
        # fallback team: most recent team in window
        last_team = pd.concat([T[["season", "week", "receiver_player_id", "posteam"]].rename(columns={"receiver_player_id": "player_id"}),
                               R[["season", "week", "rusher_player_id", "posteam"]].rename(columns={"rusher_player_id": "player_id"})]
                              ).sort_values(["season", "week"]).groupby("player_id").posteam.last()
        g["posteam"] = g.posteam.fillna(g.player_id.map(last_team))
        g = g.merge(games, on="game_id", how="left")
        g["opp"] = np.where(g.posteam == g.home_team, g.away_team, g.home_team)
        home = g.posteam == g.home_team
        # nflverse spread_line > 0 means home favoured
        g["team_spread"] = np.where(home, g.spread_line, -g.spread_line)  # +ve = team favoured
        g["implied_tt"] = g.total_line / 2 + g.team_spread / 2
        g["total_line_f"] = g.total_line
        g = g.join(P[["deep_rate", "expl_per_tgt", "adot", "yacoe", "n"]].rename(columns={"n": "tgt_n"}), on="player_id")
        g = g.join(Q[["breakaway", "expl10", "nc"]], on="player_id")
        g = g.join(last8[["tgt_share", "ay_share", "wopr", "rec_cv", "ymax"]], on="player_id")
        g = g.join(r8[["rush_cv", "cmean"]], on="player_id")
        g = g.join(O1[["opp_pass_expl"]], on="opp").join(Rd[["opp_rush_expl", "opp_rush_b15"]], on="opp")
        g["deep_x_opp"] = g.deep_rate * g.opp_pass_expl / lg_pe20
        g["brk_x_opp"] = g.breakaway * g.opp_rush_b15 / lg_b15
        for c, v in {"deep_rate": lg_deep, "expl_per_tgt": lg_expl, "adot": lg_adot, "yacoe": 0.0,
                     "breakaway": lg_b15, "expl10": lg_e10}.items():
            g[c] = g[c].fillna(v)
        feats.append(g)
    out = pd.concat(feats, ignore_index=True)
    out.to_parquet(os.path.join(HERE, "features.parquet"))
    print(out.shape, out.isna().mean().round(3)[lambda x: x > 0].to_dict())


if __name__ == "__main__":
    main()
