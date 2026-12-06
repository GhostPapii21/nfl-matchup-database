"""Walk-forward feature builders for the three receiver layers (research only; see PREREGISTRATION.md).

Every builder for a row in week W uses only 2026 REG games with week < W (and dates before the game) or completed
2023-25 seasons. Missing inputs return NaN (unknown), never zero.
"""
from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BOX = Path(os.environ.get("RCV_LAYERS_BOX", "/workspace/nfl-sim/backtest/props_wk6_12_2026"))
NV = BOX / "nflverse"
PREGAME = ROOT / "pregame"   # overridable (OOS re-grade points this at pre-kickoff versions restored from git history)
CH = ROOT / "data/historical/nflverse/charting"
NAME2ABBR = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL", "Buffalo Bills": "BUF",
    "Carolina Panthers": "CAR", "Chicago Bears": "CHI", "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE",
    "Dallas Cowboys": "DAL", "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX", "Kansas City Chiefs": "KC",
    "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC", "Los Angeles Rams": "LA", "Miami Dolphins": "MIA",
    "Minnesota Vikings": "MIN", "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT", "San Francisco 49ers": "SF",
    "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB", "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
ONE_HIGH = {"COVER_0", "COVER_1", "COVER_3"}
TWO_HIGH = {"COVER_2", "COVER_4", "COVER_6", "2_MAN"}


# ----------------------------------------------------------------------------------------------- base data
def games() -> pd.DataFrame:
    g = pd.read_csv(NV / "games.csv", low_memory=False)
    g = g[(g.season == 2026) & (g.game_type == "REG")].copy()
    g["kick_et"] = pd.to_datetime(g.gameday + " " + g.gametime).dt.tz_localize("America/New_York")
    return g


def stats() -> pd.DataFrame:
    s = pd.read_csv(NV / "stats_player_week_2026.csv", low_memory=False)
    return s[s.season_type == "REG"].copy()


def snaps_gsis() -> pd.DataFrame:
    """Snap counts keyed by gsis id (pfr_player_id -> gsis_id via nflverse roster_weekly_2026), never by name."""
    sn = pd.read_csv(NV / "snap_counts_2026.csv")
    sn = sn[sn.game_type == "REG"]
    ro = pd.read_parquet(ROOT / "data/historical/nflverse/roster_weekly_2026.parquet", columns=["pfr_id", "gsis_id"])
    mp = ro.dropna().drop_duplicates("pfr_id")
    sn = sn.merge(mp, left_on="pfr_player_id", right_on="pfr_id", how="left")
    return sn


def pbp() -> pd.DataFrame:
    cols = ["game_id", "week", "posteam", "defteam", "season_type", "play_type", "pass", "rush", "down", "wp",
            "half_seconds_remaining", "game_seconds_remaining", "drive", "receiver_player_id", "qb_dropback",
            "passer_player_id", "qb_kneel", "qb_spike", "weather", "wind"]
    p = pd.read_csv(NV / "play_by_play_2026.csv.gz", usecols=cols, low_memory=False)
    return p[p.season_type == "REG"].copy()


# ----------------------------------------------------------------------------------------------- layer 1
def history() -> pd.DataFrame:
    h = pd.read_csv(ROOT / "analysis/receiver_breakdown/history_route_coverage_2023_25.csv")
    K = 30.0
    out = h[["gsis_id", "n_targets", "ypt_all", "route_tree_targeted"]].copy()
    for a, b in (("man", "zone"), ("one_high", "two_high")):
        den = {}
        for lab in (a, b):
            n = h[f"n_tgt_vs_{lab}"].fillna(0)
            out[f"n_{lab}"] = n
            out[f"ypt_{lab}"] = (n * h[f"ypt_vs_{lab}"].fillna(h.ypt_all) + K * h.ypt_all) / (n + K)
            den[lab] = (n / h[f"tgt_share_vs_{lab}"]).replace([np.inf], np.nan)
        pooled = (out[f"n_{a}"] + out[f"n_{b}"]) / (den[a].fillna(0) + den[b].fillna(0)).replace(0, np.nan)
        for lab in (a, b):
            ts = h[f"tgt_share_vs_{lab}"]
            out[f"ts_{lab}"] = (ts.fillna(pooled) * den[lab].fillna(0) + K * pooled) / (den[lab].fillna(0) + K)
    return out.set_index("gsis_id")


def opp_cov_2025() -> tuple[pd.DataFrame, dict]:
    """Defense man share and one-high share from 2025 participation (prior season, always legal)."""
    p = pd.read_parquet(CH / "participation_2025.parquet",
                        columns=["nflverse_game_id", "possession_team", "defense_man_zone_type", "defense_coverage_type"])
    gid = p.nflverse_game_id.str.split("_")
    away, home = gid.str[2], gid.str[3]
    p["def"] = np.where(p.possession_team == away, home, away)
    p["def"] = p["def"].replace({"LAR": "LA"})
    man = p.defense_man_zone_type.map({"MAN_COVERAGE": 1.0, "ZONE_COVERAGE": 0.0})
    sh = p.defense_coverage_type.map(lambda c: 1.0 if c in ONE_HIGH else (0.0 if c in TWO_HIGH else np.nan))
    d = pd.DataFrame({"def": p["def"], "man": man, "oh": sh})
    t = d.groupby("def").agg(man=("man", "mean"), oh=("oh", "mean"), n_man=("man", "count"), n_oh=("oh", "count"))
    lg = {"man": float(d.man.mean()), "oh": float(d.oh.mean())}
    return t, lg


def sharp_snapshots() -> list[dict]:
    """Dated Sharp coverage-scheme snapshots on the box/repo. Each: date (page 'Updated'), team -> man, oh."""
    snaps = []
    def add(date, df, src, team_col="Team", man="Man Rate", zone="Zone Rate", mofc="Middle Closed Rate", mofo="Middle Open Rate"):
        df = df.copy()
        df["team"] = df[team_col].map(lambda x: NAME2ABBR.get(x, x))
        df = df[df.team.isin(NAME2ABBR.values())]
        m = df[man].astype(float) / (df[man].astype(float) + df[zone].astype(float))
        o = df[mofc].astype(float) / (df[mofc].astype(float) + df[mofo].astype(float))
        t = pd.DataFrame({"man": m.values, "oh": o.values}, index=df.team.values)
        snaps.append({"date": pd.Timestamp(date), "teams": t, "source": src, "n_teams": len(t)})
    # Oct 27 (markdown copy of the public page, 'Updated: October 27')
    md = "/workspace/nfl-database/runs/2026-11-02_SEA_CHI_ghost6/src/sharp_cov.md"
    if os.path.exists(md):
        rows = [l.strip().strip("|").split("|") for l in open(md) if l.startswith("| ") and not l.startswith("| Team") and not l.startswith("| ---")]
        rows = [[c.strip() for c in r] for r in rows if len(r) == 5]
        add("2026-10-27", pd.DataFrame(rows, columns=["Team", "Man Rate", "Zone Rate", "Middle Closed Rate", "Middle Open Rate"]), md)
    cs = pd.read_csv(ROOT / "analysis/receiver_breakdown/coverage_snapshots.csv")
    c3 = cs[cs.source_date == "2026-11-03"]
    add("2026-11-03", c3, "PR#215 coverage_snapshots.csv (as_of 2026-11-03, through W8)", team_col="team", man="man_pct",
        zone="zone_pct", mofc="mofc_pct", mofo="mofo_pct")
    for f, date in (("/workspace/nfl-database/runs/2026-11-12_matchup_run/src/sharp_cov.html", "2026-11-10"),
                    ("/workspace/nfl-database/runs/2026-11-19_matchup_run/src/sharp_cov.html", "2026-11-17"),
                    ("/workspace/nfl-database/runs/2026-11-26_matchup_run/src/sharp_cov.html", "2026-11-24"),
                    ("/workspace/nfl-database/runs/2026-12-03_matchup_run/src/sharp_cov.html", "2026-12-01")):
        if os.path.exists(f):
            add(date, pd.read_html(f)[0], f)
    return sorted(snaps, key=lambda s: s["date"])


def sharp_ypt_pos_nov24() -> pd.DataFrame | None:
    f = "/workspace/nfl-database/defense/coverage_profiles_2026-11-27/inputs/sharp_nfl-coverage-stats-by-position_2026-11-24.csv"
    if not os.path.exists(f):
        return None
    d = pd.read_csv(f)
    d["team"] = d.Team.map(lambda x: NAME2ABBR.get(x, x))
    return d.set_index("team")[["YPT Allowed WR", "YPT Allowed TE"]].astype(float)


def ngs_weekly() -> pd.DataFrame:
    n = pd.read_parquet(CH / "ngs_receiving.parquet")
    n = n[(n.season == 2026) & (n.season_type == "REG") & (n.week >= 1)]  # never week 0 (season totals)
    return n


# ----------------------------------------------------------------------------------------------- layer 2
def team_game_pace(p: pd.DataFrame) -> pd.DataFrame:
    plays = p[p.play_type.isin(["pass", "run"]) & (p.qb_kneel != 1) & (p.qb_spike != 1)].copy()
    plays = plays.sort_values(["game_id", "game_seconds_remaining"], ascending=[True, False])
    plays["next_gs"] = plays.groupby(["game_id", "drive"]).game_seconds_remaining.shift(-1)
    plays["secs"] = (plays.game_seconds_remaining - plays.next_gs).where(lambda s: (s >= 0) & (s <= 60))
    neutral = plays.down.isin([1, 2]) & plays.wp.between(0.2, 0.8) & (plays.half_seconds_remaining > 120)
    plays["neutral"] = neutral
    g = plays.groupby(["game_id", "week", "posteam"])
    tg = pd.DataFrame({
        "plays": g.size(),
        "targets": p[p.receiver_player_id.notna()].groupby(["game_id", "week", "posteam"]).size(),
        "n_neutral": g.neutral.sum(),
        "neutral_pass": plays[plays.neutral].groupby(["game_id", "week", "posteam"])["pass"].sum(),
        "neutral_secs_sum": plays[plays.neutral].groupby(["game_id", "week", "posteam"]).secs.sum(),
        "neutral_secs_n": plays[plays.neutral].groupby(["game_id", "week", "posteam"]).secs.count(),
    }).reset_index().rename(columns={"posteam": "team"})
    return tg


def prior_pace(tg: pd.DataFrame, team: str, week: int) -> dict:
    d = tg[(tg.team == team) & (tg.week < week)]
    if len(d) < 2:
        return {}
    return {"pr_targets_pg": d.targets.mean(), "pr_plays_pg": d.plays.mean(),
            "pr_neutral_pass": d.neutral_pass.sum() / d.n_neutral.sum() if d.n_neutral.sum() else np.nan,
            "pr_sec_play": d.neutral_secs_sum.sum() / d.neutral_secs_n.sum() if d.neutral_secs_n.sum() else np.nan,
            "pr_n_games": len(d)}


def game_lines(g: pd.DataFrame) -> pd.DataFrame:
    """Per game: home spread (home points favored by, + = home favored) and total, FanDuel, latest pull before kickoff.

    Sources (pull time recorded): Odds API strict-pregame cache (W1-9), repo pregame/line_history (W10) and
    pregame/direct_lines (W10-12, only if retrieved before kickoff). nflverse closing values kept separately."""
    kick = g.set_index("game_id").kick_et.dt.tz_convert("UTC")
    rows = []
    oa = pd.read_csv(ROOT / "data/historical/odds_canonical/blitz_v2/key_csvs/SCOPED_2026_W1_9_STRICT_PREGAME.csv.gz",
                     low_memory=False)
    oa = oa[oa.market.isin(["spreads", "totals"]) & (oa.book == "fanduel")].copy()
    oa["ts"] = pd.to_datetime(oa.snapshot_ts_utc, utc=True)
    for gid, d in oa.groupby("game_id"):
        if gid not in kick.index:
            continue
        d = d[d.ts < kick[gid]]
        if d.empty:
            continue
        last = d[d.ts == d.ts.max()]
        sp = last[(last.market == "spreads") & (last.outcome.map(NAME2ABBR.get) == last.home)]
        to = last[last.market == "totals"]
        if sp.empty or to.empty:
            continue
        rows.append({"game_id": gid, "home_spread_fav": -float(sp.line.iloc[0]), "total": float(to.line.iloc[0]),
                     "line_pulled_utc": d.ts.max().isoformat(), "line_source": "odds_api_cache_fanduel"})
    have = {r["game_id"] for r in rows}
    for f in sorted(glob.glob(str(PREGAME / "line_history/*.jsonl"))):
        gid = Path(f).stem
        if gid in have or gid not in kick.index:
            continue
        home = gid.split("_")[3]
        best = None
        for l in open(f):
            j = json.loads(l)
            t = pd.Timestamp(j["t"])
            fd_s = j["markets"].get("spread", {}).get("fanduel")
            fd_t = j["markets"].get("total", {}).get("fanduel")
            fd_m = j["markets"].get("moneyline", {}).get("fanduel")
            if t < kick[gid] and fd_s and fd_t and fd_m and fd_s.get("line") is not None:
                hp = fd_m["prices"].get(home)
                if hp is None:
                    continue
                mag = abs(float(fd_s["line"]))
                best = {"game_id": gid, "home_spread_fav": mag if hp < 0 else -mag, "total": float(fd_t["line"]),
                        "line_pulled_utc": t.isoformat(), "line_source": "repo_line_history_fanduel"}
        if best:
            rows.append(best)
            have.add(gid)
    for f in sorted(glob.glob(str(PREGAME / "direct_lines/2026_*.json"))):
        j = json.load(open(f))
        gid = j.get("game_id") or Path(f).stem
        if gid in have or gid not in kick.index or not j.get("retrieved_utc"):
            continue
        t = pd.Timestamp(j["retrieved_utc"])
        if t >= kick[gid]:
            continue
        fd = [r for r in j["rows"] if r.get("book") == "fanduel"]
        home = gid.split("_")[3]
        sp = [r for r in fd if r["market"] == "spread" and NAME2ABBR.get(r["side"]) == home]
        to = [r for r in fd if r["market"] == "total"]
        if sp and to:
            rows.append({"game_id": gid, "home_spread_fav": -float(sp[0]["line"]), "total": float(to[0]["line"]),
                         "line_pulled_utc": t.isoformat(), "line_source": "repo_direct_lines_fanduel"})
            have.add(gid)
    out = pd.DataFrame(rows).set_index("game_id")
    nv = g.set_index("game_id")[["spread_line", "total_line"]].rename(
        columns={"spread_line": "nv_home_spread_fav", "total_line": "nv_total"})
    return nv.join(out, how="left")
