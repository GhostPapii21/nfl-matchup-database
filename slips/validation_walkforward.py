
"""Walk-forward empirical correlation check for 2-leg pod archetypes. Research only. Not validated. Not betting advice.

Leakage control:
  * Prop lines are saved PRE-KICKOFF main-line quotes (approved books only) from data/odds_history/clean/quotes_props.csv.gz.
  * Player roles (team QB = most pass attempts, RB1 = most carries, top pass-catcher = most targets) are chosen from
    PRIOR games only (all earlier 2026 weeks plus 2025), never from the game being evaluated.
  * For each held-out week W, the correlation (phi) and lift priors are estimated ONLY from weeks < W, then the
    pod pricer's bivariate path is run with that prior rho and scored against week-W outcomes.
  * No SGP prices exist in the repo, so no EV-vs-SGP is computed here.
"""
from __future__ import annotations

import glob
import json
import resource
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from slips.pod_pricer import PodLeg, price_pod_bivariate

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "validation"
APPROVED = ["fanduel", "draftkings", "betmgm", "pinnacle"]
BOOKNAME = {"fanduel": "FanDuel", "draftkings": "DraftKings", "betmgm": "BetMGM", "pinnacle": "Pinnacle"}


def pbp_team_games():
    cols = ["game_id", "season", "week", "posteam", "home_team", "away_team", "passer_player_id", "receiver_player_id",
            "rusher_player_id", "complete_pass", "pass_attempt", "rush_attempt", "sack", "passing_yards", "receiving_yards",
            "rushing_yards", "total_home_score", "total_away_score", "spread_line", "total_line", "season_type"]
    frames = []
    for f in [ROOT / "data/historical/nflverse/pbp_2025.parquet",
              ROOT / "data/historical/nflverse/pbp_2026_w1_14_pulled_20261216T0051ET.parquet"]:
        d = pd.read_parquet(f, columns=cols)
        d = d[d.season_type == "REG"]
        frames.append(d)
    pbp = pd.concat(frames, ignore_index=True)
    # player-game aggregates
    pas = pbp[pbp.pass_attempt == 1].groupby(["season", "week", "game_id", "posteam", "passer_player_id"]).agg(
        att=("pass_attempt", "sum"), cmp=("complete_pass", "sum")).reset_index().rename(columns={"passer_player_id": "pid"})
    # targets: pass attempts with a receiver recorded (includes incompletions)
    tgt = pbp[(pbp.pass_attempt == 1) & pbp.receiver_player_id.notna()].groupby(
        ["season", "week", "game_id", "posteam", "receiver_player_id"]).size().reset_index(name="tgt").rename(columns={"receiver_player_id": "pid"})
    car = pbp[(pbp.rush_attempt == 1) & pbp.rusher_player_id.notna()].groupby(
        ["season", "week", "game_id", "posteam", "rusher_player_id"]).size().reset_index(name="car").rename(columns={"rusher_player_id": "pid"})
    stats = pbp.groupby(["season", "week", "game_id", "posteam"]).size().reset_index(name="plays")
    games = pbp.groupby("game_id").agg(season=("season", "first"), week=("week", "first"), home=("home_team", "first"),
                                       away=("away_team", "first"), hs=("total_home_score", "max"), as_=("total_away_score", "max"),
                                       spread_line=("spread_line", "first"), total_line=("total_line", "first")).reset_index()
    # player game stat lines
    rec = pbp[pbp.receiver_player_id.notna()].groupby(["game_id", "receiver_player_id"]).agg(
        receptions=("complete_pass", "sum"), rec_yards=("receiving_yards", "sum")).reset_index().rename(columns={"receiver_player_id": "pid"})
    rush = pbp[pbp.rusher_player_id.notna()].groupby(["game_id", "rusher_player_id"]).agg(
        rush_yards=("rushing_yards", "sum"), carries=("rush_attempt", "sum")).reset_index().rename(columns={"rusher_player_id": "pid"})
    return pas, tgt, car, games, rec, rush


def roles_prior(pas, tgt, car, season, week):
    """Role assignment using only games strictly before (season, week)."""
    def prior(df):
        return df[(df.season < season) | ((df.season == season) & (df.week < week))]
    p, t, c = prior(pas), prior(tgt), prior(car)
    # restrict to last ~season of data: 2025 + earlier 2026
    qb = p.groupby(["posteam", "pid"]).att.sum().reset_index().sort_values("att").groupby("posteam").tail(1)
    rb = c.groupby(["posteam", "pid"]).car.sum().reset_index().sort_values("car").groupby("posteam").tail(1)
    wr = t.groupby(["posteam", "pid"]).tgt.sum().reset_index().sort_values("tgt").groupby("posteam").tail(1)
    return (dict(zip(qb.posteam, qb.pid)), dict(zip(rb.posteam, rb.pid)), dict(zip(wr.posteam, wr.pid)))


def load_lines():
    cols = ["game_id", "season", "week", "book", "market", "player", "selection", "line", "american",
            "alt", "snapshot_utc", "pregame"]
    parts = []
    for chunk in pd.read_csv(ROOT / "data/odds_history/clean/quotes_props.csv.gz", usecols=cols, chunksize=100_000):
        parts.append(chunk[(chunk.season == 2026) & chunk.book.isin(APPROVED) & (chunk.pregame == True) & (chunk.alt == False)])
    q = pd.concat(parts, ignore_index=True)
    q = q.sort_values("snapshot_utc").groupby(["game_id", "book", "market", "player", "selection"]).tail(1)
    piv = q.pivot_table(index=["game_id", "week", "market", "player", "book"], columns="selection",
                        values=["line", "american"], aggfunc="first")
    piv.columns = [f"{a}_{b}" for a, b in piv.columns]
    piv = piv.reset_index()
    piv = piv.dropna(subset=["line_over"])
    piv["book_rank"] = piv.book.map({b: i for i, b in enumerate(APPROVED)})
    piv = piv.sort_values("book_rank").groupby(["game_id", "market", "player"]).head(1)
    return piv


def name_to_id():
    files = sorted(glob.glob(str(ROOT / "data/historical/nflverse/roster_weekly_2026_pulled_*.parquet")))
    r = pd.read_parquet(files[-1], columns=["full_name", "gsis_id", "team"]).dropna()
    m = {}
    for n, g in zip(r.full_name, r.gsis_id):
        m.setdefault(n, g)
    return m


def main():
    pas, tgt, car, games, rec, rush = pbp_team_games()
    lines = load_lines()
    n2i = name_to_id()
    lines["pid"] = lines.player.map(n2i)
    unmatched = int(lines.pid.isna().sum())
    g26 = games[games.season == 2026].set_index("game_id")
    rec_i = rec.set_index(["game_id", "pid"])
    rush_i = rush.set_index(["game_id", "pid"])
    pas_i = pas.set_index(["game_id", "pid"])

    line_idx = {(r.game_id, r.market, r.pid): r for r in lines.itertuples() if isinstance(r.pid, str)}

    obs = []  # one row per team-game pair observation
    weeks = sorted(g26.week.unique())
    role_cache = {w: roles_prior(pas, tgt, car, 2026, w) for w in weeks}
    for gid, g in g26.iterrows():
        wk = int(g.week)
        qb, rb, wr = role_cache[wk]
        total_pts = g.hs + g.as_
        for team in (g.home, g.away):
            opp = g.away if team == g.home else g.home
            team_margin = (g.hs - g.as_) if team == g.home else (g.as_ - g.hs)
            team_spread = -g.spread_line if team == g.home else g.spread_line  # spread_line = home favored by
            row = {"week": wk, "game_id": gid, "team": team}
            # QB completions (synthetic line: prior median; no book completions market in repo)
            qid = qb.get(team)
            if qid is not None and (gid, qid) in pas_i.index:
                prior_c = pas[(pas.pid == qid) & ((pas.season < 2026) | (pas.week < wk))].cmp
                if len(prior_c) >= 3:
                    ln = float(np.floor(prior_c.median()) + 0.5)
                    row["qb_cmp_over_synth"] = int(pas_i.loc[(gid, qid)].cmp > ln)
            wid = wr.get(team)
            rid = rb.get(team)
            if wid is not None:
                lr = line_idx.get((gid, "player_receptions", wid))
                if lr is not None and (gid, wid) in rec_i.index:
                    row["wr_rec_over"] = int(rec_i.loc[(gid, wid)].receptions > lr.line_over)
                    row["wr_rec_line"] = lr.line_over
                ly = line_idx.get((gid, "player_receiving_yards", wid))
                if ly is not None and (gid, wid) in rec_i.index:
                    row["wr_yds_over"] = int(rec_i.loc[(gid, wid)].rec_yards > ly.line_over)
            if rid is not None:
                lrb = line_idx.get((gid, "player_rushing_yards", rid))
                if lrb is not None and (gid, rid) in rush_i.index:
                    row["rb_rush_over"] = int(rush_i.loc[(gid, rid)].rush_yards > lrb.line_over)
            row["team_favorite"] = int(team_spread < 0)
            row["team_spread_cover"] = int(team_margin + team_spread > 0) if not pd.isna(team_spread) else None
            row["total_over"] = int(total_pts > g.total_line) if not pd.isna(g.total_line) else None
            row["total_under"] = int(total_pts < g.total_line) if not pd.isna(g.total_line) else None
            # opposing RB rush over
            orid = rb.get(opp)
            if orid is not None:
                lorb = line_idx.get((gid, "player_rushing_yards", orid))
                if lorb is not None and (gid, orid) in rush_i.index:
                    row["opp_rb_rush_over"] = int(rush_i.loc[(gid, orid)].rush_yards > lorb.line_over)
            obs.append(row)
    df = pd.DataFrame(obs)
    df.to_csv(OUT / "walkforward_team_game_observations.csv", index=False)

    pairs = {
        "zone_beater_proxy: QB completions over (synthetic prior-median line) + top pass-catcher receptions over": ("qb_cmp_over_synth", "wr_rec_over", None),
        "shootout_pass_stack: game total over + top pass-catcher receptions over": ("total_over", "wr_rec_over", None),
        "favorite_rb_script: favored team spread cover + RB1 rush yards over": ("team_spread_cover", "rb_rush_over", "team_favorite"),
        "conflict: game total under + top pass-catcher receiving yards over": ("total_under", "wr_yds_over", None),
        "conflict: RB1 rush over + opposing RB1 rush over": ("rb_rush_over", "opp_rb_rush_over", None),
    }

    def stats(sub, a, b):
        sub = sub.dropna(subset=[a, b])
        n = len(sub)
        if n < 5:
            return {"n": n}
        x, y = sub[a].astype(float).values, sub[b].astype(float).values
        pa, pb, pj = x.mean(), y.mean(), (x * y).mean()
        phi = float(np.corrcoef(x, y)[0, 1]) if x.std() > 0 and y.std() > 0 else float("nan")
        return {"n": n, "hit_a": pa, "hit_b": pb, "joint": pj, "indep": pa * pb,
                "lift": pj / (pa * pb) if pa * pb > 0 else None, "phi": phi}

    results = {"unmatched_quote_players": unmatched, "pairs": {}}
    for name, (a, b, cond) in pairs.items():
        sub = df if cond is None else df[df[cond] == 1]
        full = stats(sub, a, b)
        wf = []
        for w in sorted(sub.week.unique()):
            train = sub[sub.week < w]
            test = sub[sub.week == w]
            st_tr, st_te = stats(train, a, b), stats(test, a, b)
            if st_tr.get("n", 0) < 30 or st_te.get("n", 0) < 5 or "phi" not in st_tr:
                continue
            rho = st_tr["phi"]
            if not np.isfinite(rho):
                continue
            test = test.dropna(subset=[a, b])
            # predicted probabilities: use prior-week marginal hit rates (market-free), priced via pricer where rho>0
            pa, pb = st_tr["hit_a"], st_tr["hit_b"]
            if rho > 0.0:
                la = PodLeg("WF", "receptions", "A", "T", "over", 1.5, "FanDuel", -110, marginal_prob=min(max(pa, 1e-3), 1 - 1e-3))
                lb = PodLeg("WF", "rec_yards", "B", "T", "over", 1.5, "FanDuel", -110, marginal_prob=min(max(pb, 1e-3), 1 - 1e-3))
                try:
                    pr = price_pod_bivariate(la, lb, 250, sgp_book="FanDuel", rho=float(np.clip(rho, -0.95, 0.95)), n_trials=2000)
                    p_joint_pred = pr.p_joint
                except ValueError:
                    p_joint_pred = pa * pb
            else:
                # negative prior correlation: evaluate the Gaussian-copula joint directly (pair would be rejected by the pricer)
                rng = np.random.default_rng(7)
                z1 = rng.standard_normal(20000); z2 = rng.standard_normal(20000)
                xb = rho * z1 + np.sqrt(1 - rho * rho) * z2
                p_joint_pred = float(np.mean((z1 <= norm.ppf(pa)) & (xb <= norm.ppf(pb))))
            y = (test[a].astype(float) * test[b].astype(float)).values
            wf.append({"week": int(w), "train_n": st_tr["n"], "train_phi": round(rho, 4), "train_lift": round(st_tr["lift"], 4),
                       "test_n": int(len(y)), "test_joint_hit": round(float(y.mean()), 4),
                       "pred_joint": round(float(p_joint_pred), 4), "pred_indep": round(float(pa * pb), 4),
                       "brier_joint": float(np.mean((p_joint_pred - y) ** 2)), "brier_indep": float(np.mean((pa * pb - y) ** 2)),
                       "rho_source": "walk_forward_prior_weeks_phi"})
        n_tot = sum(r["test_n"] for r in wf)
        agg = {}
        if n_tot:
            agg = {"heldout_n": n_tot,
                   "brier_joint_weighted": round(sum(r["brier_joint"] * r["test_n"] for r in wf) / n_tot, 5),
                   "brier_indep_weighted": round(sum(r["brier_indep"] * r["test_n"] for r in wf) / n_tot, 5)}
        results["pairs"][name] = {"full_sample_descriptive": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in full.items()},
                                  "walk_forward": wf, "aggregate": agg}
    results["maxrss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    json.dump(results, open(OUT / "walkforward_results.json", "w"), indent=2)
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    main()
