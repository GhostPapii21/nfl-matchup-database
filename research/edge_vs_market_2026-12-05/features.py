"""Join FanDuel open/close main lines to outcomes, a simple volume-first distribution model, and the engines.

Inputs (all point-in-time: only weeks < the bet's week feed the model):
  snapshots.csv (build_snapshots.py), 2026 pbp/snaps/roster (latest pulls on main), 2025 weekly stats (priors),
  research/book_test_2026-12-02/scored_props.csv and research/book_edge_backtest_2026-12-01/main_lines_scored.csv
  (walk-forward engine P(over) at the pre-kick median line: p_mc sim_v7, p_sp spatial, p_eq W_vol/X_script).
Output: rows.csv, one row per game x player x market with open & close FanDuel lines.

Volume-first model ("vf"): targets ~ NegBin(mean, k), catches ~ Binomial(targets, shrunk catch rate),
yards = sum of shifted-Gamma per-catch yards (shrunk yds/catch). Zero-target and zero-catch games come out naturally.
"""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NV = ROOT / "data/historical/nflverse"
PULL = "w1_12_pulled_20261201T1507Z"
K_TGT = 13.1            # NegBin size, method-of-moments fit on 2025 walk-forward target residuals
CATCH_SHIFT, CATCH_SHAPE = 2.0, 1.6   # per-catch yards = Gamma(shape, (ypc+shift)/shape) - shift (2024 pbp: mean 10.9, sd 9.8)
N_SIM = 20000
rng = np.random.default_rng(7)

def norm(s): return " ".join(str(s).lower().replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())

# ---------- 2026 player-game table ----------
pbp = pd.read_parquet(NV / f"pbp_2026_{PULL}.parquet", columns=["game_id", "week", "season_type", "posteam", "receiver_player_id", "complete_pass",
                                                                    "receiving_yards", "play_type", "two_point_attempt", "pass_attempt", "sack"])
pbp = pbp[pbp.season_type == "REG"]
tg = pbp[(pbp.play_type == "pass") & (pbp.two_point_attempt == 0) & pbp.receiver_player_id.notna()]
pg = tg.groupby(["game_id", "week", "posteam", "receiver_player_id"]).agg(targets=("complete_pass", "size"), rec=("complete_pass", "sum"),
                                                                         yds=("receiving_yards", lambda x: x.fillna(0).sum())).reset_index()
pg = pg.rename(columns={"receiver_player_id": "gsis_id", "posteam": "team"})
ros = pd.read_parquet(NV / f"roster_weekly_2026_{PULL}.parquet")
snaps = pd.read_parquet(NV / f"snaps_2026_{PULL}.parquet")
snaps = snaps[(snaps.game_type == "REG") & (snaps.offense_snaps > 0)]
pfr2g = ros.dropna(subset=["pfr_id", "gsis_id"]).drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
snaps["gsis_id"] = snaps.pfr_player_id.map(pfr2g)
played = snaps.dropna(subset=["gsis_id"])[["game_id", "week", "team", "gsis_id", "offense_pct"]]
pg = played.merge(pg.drop(columns=["team"]), on=["game_id", "week", "gsis_id"], how="outer").fillna({"targets": 0, "rec": 0, "yds": 0})
pg = pg.sort_values(["gsis_id", "week"])

# position priors from 2025 (catch rate, yds/catch)
s25 = pd.read_parquet(NV / "stats_player_week_2025.parquet")
s25 = s25[(s25.season_type == "REG") & s25.position.isin(["WR", "TE", "RB"])]
pri = s25.groupby("position")[["targets", "receptions", "receiving_yards"]].sum()
CR = (pri.receptions / pri.targets).to_dict(); YPC = (pri.receiving_yards / pri.receptions).to_dict()
pos = ros.drop_duplicates("gsis_id").set_index("gsis_id").position.to_dict()

# ---------- lines: open & close ----------
sn = pd.read_csv(HERE / "snapshots.csv")
key = ["game_id", "player_norm", "market"]
g = sn.groupby(key)
op, cl = g.first(), g.last()
lines = op[["week", "line", "over", "under", "p_over_nv", "hours_to_ko"]].add_suffix("_o").join(
    cl[["line", "over", "under", "p_over_nv", "hours_to_ko"]].add_suffix("_c")).reset_index()
lines["n_snaps"] = g.size().values
lines = lines.rename(columns={"week_o": "week"})

# name -> gsis within the game's two teams
ros["nm"] = ros.full_name.map(norm)
ros["nm2"] = (ros.football_name.fillna(ros.first_name) + " " + ros.last_name).map(norm)
def resolve(gid, nm):
    w = int(gid.split("_")[1]); teams = gid.split("_")[2:]
    r = ros[(ros.week <= w) & ros.team.isin(teams)]
    m = r[(r.nm == nm) | (r.nm2 == nm)]
    if m.empty and len(nm.split()) >= 2:  # last-name + first initial fallback
        f, *_, l = nm.split()
        m = r[(r.last_name.map(norm) == l) & (r.first_name.str[0].str.lower() == f[0])]
    ids = m.gsis_id.dropna().unique()
    return ids[0] if len(ids) == 1 else None
lines["gsis_id"] = [resolve(a, b) for a, b in zip(lines.game_id, lines.player_norm)]
lines["pos"] = lines.gsis_id.map(pos)

# ---------- model per player-week ----------
cache = {}
def sim(gid_, pid, w):
    if (pid, w) in cache: return cache[(pid, w)]
    h = pg[(pg.gsis_id == pid) & (pg.week < w)]
    if len(h) < 2: cache[(pid, w)] = None; return None
    p = pos.get(pid, "WR"); p = p if p in CR else "WR"
    mu_t = 0.6 * h.targets.mean() + 0.4 * h.targets.tail(3).mean()
    cr = (h.rec.sum() + 20 * CR[p]) / (h.targets.sum() + 20)
    ypc = (h.yds.sum() + 15 * YPC[p]) / (h.rec.sum() + 15)
    T = rng.negative_binomial(K_TGT, K_TGT / (K_TGT + mu_t), N_SIM)
    R = rng.binomial(T, cr)
    sc = (ypc + CATCH_SHIFT) / CATCH_SHAPE
    # sum of R iid Gamma(a, sc) = Gamma(R*a, sc); minus the shift per catch; 0 when R = 0
    Y = rng.gamma(np.maximum(CATCH_SHAPE * R, 1e-9), sc) * (R > 0) - CATCH_SHIFT * R
    out = dict(vf_tgt=mu_t, vf_rec=R.mean(), vf_yds=Y.mean(), med_yds=h.yds.median(), med_rec=h.rec.median(),
               l3_yds=h.yds.tail(3).mean(), szn_yds=h.yds.mean(), szn_rec=h.rec.mean(), n_games=len(h),
               tgt_trend=h.targets.tail(3).mean() - h.targets.mean(), R=R, Y=Y)
    cache[(pid, w)] = out; return out

rows = []
for r in lines.itertuples(index=False):
    d = r._asdict()
    if r.gsis_id:
        s = sim(r.game_id, r.gsis_id, r.week)
        if s:
            X = s["R"] if r.market == "receptions" else s["Y"]
            for sfx in ("o", "c"):
                d[f"vf_p_{sfx}"] = float((X > getattr(r, f"line_{sfx}")).mean())
            # survival at fixed points around the open line, for translating close prices back to the open line
            d["vf_shift"] = float((X > r.line_o).mean() - (X > r.line_c).mean())
            d.update({k: v for k, v in s.items() if k not in ("R", "Y")})
        a = pg[(pg.gsis_id == r.gsis_id) & (pg.game_id == r.game_id)]
        if len(a):
            d["act_tgt"], d["act_rec"], d["act_yds"] = a.targets.iloc[0], a.rec.iloc[0], a.yds.iloc[0]
    rows.append(d)
df = pd.DataFrame(rows)
df["actual"] = np.where(df.market == "receptions", df.act_rec, df.act_yds)

# engines (walk-forward, already scored in earlier PRs) at their own pre-kick line
eng = pd.read_csv(ROOT / "research/book_test_2026-12-02/scored_props.csv")
eng = eng[eng.market.isin(["receiving_yards", "receptions"])][["game_id", "player_id", "market", "line", "p_mc", "p_eq", "p_sp"]]
eng = eng.rename(columns={"player_id": "gsis_id", "line": "eng_line"}).drop_duplicates(["game_id", "gsis_id", "market"])
df = df.merge(eng, on=["game_id", "gsis_id", "market"], how="left")
df.to_csv(HERE / "rows.csv", index=False)
print(len(df), "lines;", df.gsis_id.notna().sum(), "resolved;", df.vf_p_o.notna().sum(), "modelled;", df.actual.notna().sum(), "settled;",
      df.p_mc.notna().sum(), "with engine rows")
