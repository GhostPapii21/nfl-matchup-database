"""Build carry-level, RB-game and team-game tables for the RB-D1..D8 audit (2024-2026 regular season).

Sources (hashes recorded in data_manifest.json):
  2024 pbp  data/historical/nflverse/play_by_play_2024.parquet (repo)
  2025 pbp  nflverse release pbp/play_by_play_2025.parquet (download; NFLVERSE_PBP_DIR, default /tmp/nfldata)
  2026 pbp  data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet (repo)
  FTN charting 2024-2026 (box count, RPO), snaps 2024-2026, rosters 2024-2026.
Nothing here uses a market. Outputs go to OUT (default /tmp/rb_audit).
"""
import hashlib, json, os
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NV = ROOT / "data/historical/nflverse"
EXT = Path(os.environ.get("NFLVERSE_PBP_DIR", "/tmp/nfldata"))
OUT = Path(os.environ.get("RB_AUDIT_OUT", "/tmp/rb_audit")); OUT.mkdir(parents=True, exist_ok=True)
PBP = {2024: NV / "play_by_play_2024.parquet", 2025: EXT / "play_by_play_2025.parquet",
       2026: NV / "pbp_2026_w1_12_pulled_20261201T1507Z.parquet"}
ROS = {2024: EXT / "roster_2024.parquet", 2025: EXT / "roster_2025.parquet", 2026: NV / "roster_weekly_2026_w1_12_pulled_20261201T1507Z.parquet"}
SNAP = {2024: NV / "snap_counts_2024.parquet", 2025: NV / "snaps_2025.parquet", 2026: NV / "snaps_2026_w1_12_pulled_20261201T1507Z.parquet"}
FTN = {y: NV / f"charting/ftn_charting_{y}.parquet" for y in (2024, 2025, 2026)}
LANES = ["LE", "LT", "LG", "M", "RG", "RT", "RE"]
COLS = ["season", "season_type", "week", "game_id", "play_id", "posteam", "defteam", "home_team", "play_type", "qb_scramble",
        "qb_kneel", "rusher_player_id", "receiver_player_id", "passer_player_id", "run_location", "run_gap", "yards_gained",
        "rushing_yards", "receiving_yards", "complete_pass", "pass_attempt", "sack", "yardline_100", "down", "ydstogo", "qtr",
        "game_seconds_remaining", "score_differential", "shotgun", "no_huddle", "epa", "success", "touchdown", "fumble_lost",
        "two_point_attempt", "qb_spike", "pass_location", "air_yards", "result", "total_home_score", "total_away_score",
        "posteam_score_post", "defteam_score_post", "spread_line", "total_line"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def lane(loc, gap):
    if loc == "middle": return "M"
    if loc not in ("left", "right") or gap not in ("end", "tackle", "guard"): return None
    return ("L" if loc == "left" else "R") + {"end": "E", "tackle": "T", "guard": "G"}[gap]


def main():
    manifest = {}
    pos, pfr = {}, {}
    for y, p in ROS.items():
        r = pd.read_parquet(p); manifest[str(p.relative_to(ROOT) if ROOT in p.parents else p)] = sha(p)
        for g, ps, pf in zip(r.gsis_id, r.position, r.pfr_id):
            if isinstance(g, str):
                pos[(y, g)] = ps
                if isinstance(pf, str): pfr[pf] = g
    car, rbg, tg = [], [], []
    for y, p in PBP.items():
        manifest[str(p)] = sha(p)
        d = pd.read_parquet(p, columns=COLS)
        d = d[(d.season_type == "REG")]
        f = pd.read_parquet(FTN[y], columns=["nflverse_game_id", "nflverse_play_id", "n_defense_box", "is_rpo", "n_offense_backfield"])
        f = f.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"}).drop_duplicates(["game_id", "play_id"])
        d = d.merge(f, on=["game_id", "play_id"], how="left")
        d["pos_r"] = [pos.get((y, i)) for i in d.rusher_player_id]
        d["pos_t"] = [pos.get((y, i)) for i in d.receiver_player_id]
        nonplay = d.two_point_attempt.fillna(0).eq(1)
        run = d.play_type.eq("run") & d.qb_scramble.fillna(0).eq(0) & ~nonplay & d.rusher_player_id.notna()
        c = d[run].copy()
        c["lane"] = [lane(a, b) for a, b in zip(c.run_location, c.run_gap)]
        c["yards"] = c.rushing_yards.fillna(c.yards_gained)
        c["is_rb"] = c.pos_r.eq("RB") | c.pos_r.eq("FB")
        car.append(c[["season", "week", "game_id", "play_id", "posteam", "defteam", "rusher_player_id", "pos_r", "is_rb", "lane",
                      "yards", "yardline_100", "down", "ydstogo", "qtr", "game_seconds_remaining", "score_differential", "shotgun",
                      "n_defense_box", "is_rpo", "epa", "success", "touchdown", "fumble_lost"]])
        # team-game volume (offense)
        dp = d.play_type.eq("pass") & ~nonplay & d.qb_spike.fillna(0).eq(0)
        d["designed_run"] = run.astype(int)
        d["rb_carry"] = (run & (d.pos_r.isin(["RB", "FB"]))).astype(int)
        d["qb_run"] = (run & d.pos_r.eq("QB")).astype(int)
        d["dropback"] = (dp | d.qb_scramble.fillna(0).eq(1)).astype(int)
        d["target"] = (d.pass_attempt.fillna(0).eq(1) & d.receiver_player_id.notna() & ~nonplay).astype(int)
        d["rb_target"] = (d.target.eq(1) & d.pos_t.isin(["RB", "FB"])).astype(int)
        d["off_play"] = (d.designed_run.eq(1) | d.dropback.eq(1)).astype(int)
        t = d[d.posteam.notna()].groupby(["season", "week", "game_id", "posteam", "defteam"]).agg(
            plays=("off_play", "sum"), runs=("designed_run", "sum"), rb_carries=("rb_carry", "sum"), qb_runs=("qb_run", "sum"),
            dropbacks=("dropback", "sum"), targets=("target", "sum"), rb_targets=("rb_target", "sum")).reset_index()
        last = d.sort_values("play_id").groupby("game_id").tail(1).set_index("game_id")
        hs, as_ = last.total_home_score, last.total_away_score
        home = d.groupby("game_id").home_team.first()
        t["home"] = [int(home[g] == p) for g, p in zip(t.game_id, t.posteam)]
        t["final_margin"] = [(hs[g] - as_[g]) * (1 if h else -1) for g, h in zip(t.game_id, t.home)]
        sl = d.groupby("game_id")[["spread_line", "total_line"]].first()
        t["spread_line"] = [sl.spread_line[g] * (1 if h else -1) for g, h in zip(t.game_id, t.home)]  # + = team favored
        t["total_line"] = [sl.total_line[g] for g in t.game_id]
        tg.append(t)
        # RB player-game production from pbp
        c2 = c[c.is_rb]
        rush = c2.groupby(["game_id", "posteam", "rusher_player_id"]).agg(
            carries=("yards", "size"), rush_yds=("yards", "sum"), q1_carries=("qtr", lambda s: (s == 1).sum()),
            rz_carries=("yardline_100", lambda s: (s <= 20).sum()), long=("yards", "max")).reset_index().rename(columns={"rusher_player_id": "player_id"})
        q1 = c2[c2.qtr == 1].groupby(["game_id", "rusher_player_id"]).yards.sum().rename("q1_yds")
        rush = rush.join(q1, on=["game_id", "player_id"]).fillna({"q1_yds": 0})
        tt = d[d.target.eq(1) & d.pos_t.isin(["RB", "FB"])]
        rec = tt.groupby(["game_id", "posteam", "receiver_player_id"]).agg(
            targets=("target", "sum"), receptions=("complete_pass", "sum"),
            rec_yds=("receiving_yards", lambda s: s.fillna(0).sum())).reset_index().rename(columns={"receiver_player_id": "player_id"})
        g = rush.merge(rec, on=["game_id", "posteam", "player_id"], how="outer")
        # zero-touch appearances from snap counts
        s = pd.read_parquet(SNAP[y]); manifest[str(SNAP[y])] = sha(SNAP[y])
        s = s[(s.game_type == "REG") & s.position.isin(["RB", "FB"]) & ((s.offense_snaps > 0))]
        s = s.assign(player_id=s.pfr_player_id.map(pfr)).dropna(subset=["player_id"])
        s = s.rename(columns={"team": "posteam"})[["game_id", "posteam", "player_id", "offense_snaps", "offense_pct"]]
        g = g.merge(s, on=["game_id", "posteam", "player_id"], how="outer")
        g["season"] = y
        g["week"] = g.game_id.str.slice(5, 7).astype(int)
        for k in ("carries", "rush_yds", "q1_carries", "q1_yds", "rz_carries", "targets", "receptions", "rec_yds"):
            g[k] = g[k].fillna(0)
        g["pos"] = [pos.get((y, i)) for i in g.player_id]
        g = g[g.pos.isin(["RB", "FB"]) | (g.carries > 0)]
        rbg.append(g)
    car = pd.concat(car, ignore_index=True); rbg = pd.concat(rbg, ignore_index=True); tg = pd.concat(tg, ignore_index=True)
    car["t"] = car.season * 100 + car.week; rbg["t"] = rbg.season * 100 + rbg.week; tg["t"] = tg.season * 100 + tg.week
    rbg = rbg.merge(tg[["game_id", "posteam", "defteam", "rb_carries", "rb_targets", "runs", "dropbacks", "plays", "final_margin",
                        "spread_line", "total_line", "home"]], on=["game_id", "posteam"], how="left")
    car.to_parquet(OUT / "carries.parquet"); rbg.to_parquet(OUT / "rb_games.parquet"); tg.to_parquet(OUT / "team_games.parquet")
    json.dump(manifest, open(Path(__file__).parent / "data_manifest.json", "w"), indent=1)
    print("carries", len(car), "rb carries", int(car.is_rb.sum()), "lane missing", float(car[car.is_rb].lane.isna().mean()))
    print("rb games", len(rbg), "zero-carry appearances", int((rbg.carries == 0).sum()), "team games", len(tg))
    print(rbg.groupby("season").size().to_dict())


if __name__ == "__main__":
    main()
