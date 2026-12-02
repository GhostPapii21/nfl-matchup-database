"""Build leakage-safe receiving/rushing tail datasets from archived PBP.

Past outcomes are lagged predictors; current-game outcome columns are labels.
No current-game result is included in a predictor field.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from collections import defaultdict, deque
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    2024: ROOT / "data/historical/nflverse/play_by_play_2024.parquet",
    2025: ROOT / "fixtures/week8/phase_walk/src/pbp25.parquet",
    2026: ROOT / "data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet",
}
REQ = {"game_id", "game_date", "week", "season", "posteam", "defteam", "play_type", "pass_attempt", "complete_pass", "receiver_player_id", "receiving_yards", "air_yards", "yards_after_catch", "rusher_player_id", "rushing_yards", "rush_attempt"}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def _num(s, default=0):
    return pd.to_numeric(s, errors="coerce").fillna(default)


def build_frame(frame: pd.DataFrame, partition_by_game: dict[str, str], source_shas: dict[int, str] | str) -> tuple[list[dict], list[dict]]:
    missing = REQ - set(frame.columns)
    if missing:
        raise ValueError(f"PBP schema missing required columns: {sorted(missing)}")
    d = frame.copy()
    d["game_date"] = pd.to_datetime(d.game_date, errors="coerce", utc=True)
    d = d[d.game_id.notna() & d.game_date.notna()].copy()
    for c in ("week", "season", "pass_attempt", "complete_pass", "rush_attempt", "receiving_yards", "rushing_yards", "air_yards", "yards_after_catch", "pass_touchdown", "rush_touchdown"):
        if c not in d: d[c] = 0
        d[c] = _num(d[c])
    d["is_target"] = d.receiver_player_id.notna() & (d.play_type.eq("pass") | d.pass_attempt.eq(1) | d.complete_pass.eq(1))
    rec = d[d.is_target].copy()
    rec["player_id"] = rec.receiver_player_id.astype(str)
    rec["rec_yards_label"] = rec.receiving_yards
    rec["receptions_label"] = rec.complete_pass
    rec["explosive_receptions_label"] = (rec.complete_pass.eq(1) & rec.receiving_yards.ge(20)).astype(int)
    rec["deep_targets_label"] = (rec.air_yards.ge(20)).astype(int)
    rec["explosive_targets_label"] = (rec.air_yards.ge(20) | (rec.complete_pass.eq(1) & rec.receiving_yards.ge(20))).astype(int)
    rec["rec_td_label"] = _num(rec.get("pass_touchdown", pd.Series(0, index=rec.index)))
    rec["yac_label"] = rec.yards_after_catch
    rec_agg = rec.groupby(["game_id", "game_date", "season", "week", "posteam", "defteam", "player_id"], dropna=False).agg(
        targets_label=("is_target", "sum"), receptions_label=("receptions_label", "sum"), receiving_yards_label=("rec_yards_label", "sum"),
        explosive_receptions_label=("explosive_receptions_label", "sum"), deep_targets_label=("deep_targets_label", "sum"),
        explosive_targets_label=("explosive_targets_label", "sum"), rec_td_label=("rec_td_label", "sum"), yac_label=("yac_label", "sum"),
        air_yards_total_label=("air_yards", "sum"),
    ).reset_index().rename(columns={"posteam":"team", "defteam":"opponent"})
    run = d[d.rusher_player_id.notna() & d.rush_attempt.eq(1)].copy()
    run["player_id"] = run.rusher_player_id.astype(str)
    run["explosive_rush_label"] = (run.rushing_yards.ge(10)).astype(int)
    run["rush_yards_label"] = run.rushing_yards
    run["rush_td_label"] = _num(run.get("rush_touchdown", pd.Series(0, index=run.index)))
    run_agg = run.groupby(["game_id", "game_date", "season", "week", "posteam", "defteam", "player_id"], dropna=False).agg(
        designed_rushes_label=("rush_attempt", "sum"), rushing_yards_label=("rush_yards_label", "sum"),
        explosive_rushes_label=("explosive_rush_label", "sum"), rush_td_label=("rush_td_label", "sum"),
    ).reset_index().rename(columns={"posteam":"team", "defteam":"opponent"})

    if isinstance(source_shas, str): source_shas = {int(s): source_shas for s in d.season.dropna().unique()}
    rec_rows = _add_pregame(rec_agg, "receiving", partition_by_game, source_shas)
    run_rows = _add_pregame(run_agg, "rushing", partition_by_game, source_shas)
    return rec_rows, run_rows


def _add_pregame(agg: pd.DataFrame, kind: str, partitions: dict[str, str], source_shas: dict[int, str]) -> list[dict]:
    if agg.empty: return []
    sort = agg.sort_values(["game_date", "game_id", "player_id"])
    stat_cols = (["targets_label", "receptions_label", "receiving_yards_label", "explosive_receptions_label", "deep_targets_label", "explosive_targets_label", "rec_td_label", "yac_label", "air_yards_total_label"] if kind == "receiving" else ["designed_rushes_label", "rushing_yards_label", "explosive_rushes_label", "rush_td_label"])
    player_hist = defaultdict(lambda: deque(maxlen=10))
    team_hist = defaultdict(lambda: deque(maxlen=50))
    league_hist = defaultdict(lambda: deque(maxlen=5000))
    team_games = sort.groupby(["game_id", "season", "opponent"], dropna=False)[stat_cols].sum().reset_index()
    out = []
    # Date batches are evaluated before any game from that date is added, so
    # simultaneous contests cannot leak into each other.
    for date, day in sort.groupby("game_date", sort=True):
        for row in day.to_dict("records"):
            pid_key = (int(row["season"]), row["player_id"])
            opponent_key = (int(row["season"]), row["opponent"])
            prev = list(player_hist[pid_key])
            team_prev = list(team_hist[opponent_key])
            league_prev = list(league_hist[int(row["season"])])
            result = {k: v for k, v in row.items() if k not in ("game_date",)}
            result.update(kind=kind, game_date=date.isoformat(), partition=partitions.get(str(row["game_id"]), "unassigned"), source_sha256=source_shas.get(int(row["season"])))
            for stat in stat_cols:
                vals = [float(x[stat]) for x in prev]
                result[f"pregame_{stat}_last5_mean"] = sum(vals[-5:]) / len(vals[-5:]) if vals else None
                result[f"pregame_{stat}_last10_mean"] = sum(vals) / len(vals) if vals else None
                allowed_vals = [float(x[stat]) for x in team_prev]
                result[f"pregame_opp_{stat}_allowed_last5_mean"] = sum(allowed_vals[-5:]) / len(allowed_vals[-5:]) if allowed_vals else None
                league_vals = [float(x[stat]) for x in league_prev]
                lmean = sum(league_vals) / len(league_vals) if league_vals else None
                result[f"pregame_league_{stat}_mean"] = lmean
                result[f"pregame_opp_{stat}_adjusted"] = (result[f"pregame_opp_{stat}_allowed_last5_mean"] / lmean if lmean and result[f"pregame_opp_{stat}_allowed_last5_mean"] is not None else None)
            result.update(route_participation="UNAVAILABLE_FROM_PBP", snap_share="UNAVAILABLE_IN_THIS_FEATURE_SOURCE", separation="UNAVAILABLE", individual_coverage="UNAVAILABLE", coverage_shell="UNAVAILABLE", pressure_context="PARTIAL_QB_HIT_ONLY_NOT_PRESSURE_TIME")
            out.append(result)
        # Add prior-date records after all today's feature rows are generated.
        for row in day.to_dict("records"):
            pid_key = (int(row["season"]), row["player_id"])
            opponent_key = (int(row["season"]), row["opponent"])
            history = {s: row[s] for s in stat_cols}
            player_hist[pid_key].append(history)
        day_teams = team_games[team_games.game_id.isin(day.game_id.unique())]
        for observation in day_teams.to_dict("records"):
            team_hist[(int(observation["season"]), observation["opponent"])].append({s: observation[s] for s in stat_cols})
            league_hist[int(observation["season"])].append({s: observation[s] for s in stat_cols})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("research/historical_tail_features"))
    ap.add_argument("--weeks-2026", default="1-12")
    args = ap.parse_args()
    frames, manifests, source_shas = [], [], {}
    for year, path in SOURCES.items():
        if not path.exists():
            manifests.append({"year":year,"status":"MISSING","path":str(path)})
            continue
        frame = pd.read_parquet(path)
        if year == 2026:
            lo, hi = [int(x) for x in args.weeks_2026.split("-")]
            frame = frame[frame.week.between(lo, hi)]
        frames.append(frame)
        source_shas[year] = digest(path)
        status = "AVAILABLE_UNVERIFIED_LOCAL_FIXTURE" if year == 2025 else "AVAILABLE_EXISTING_NFLVERSE_COMPATIBLE_PBP"
        manifests.append({"year":year,"status":status,"path":str(path.relative_to(ROOT)),"sha256":digest(path),"rows":len(frame),"seasons":sorted(int(x) for x in frame.season.dropna().unique()),"max_week":int(frame.week.max()) if len(frame) else None,"upstream_retrieved_at":"UNKNOWN"})
    if not frames: raise SystemExit("No usable PBP source input")
    d = pd.concat(frames, ignore_index=True, sort=False)
    partitions = {}
    for row in d[["game_id", "season", "week"]].drop_duplicates().itertuples(index=False):
        season, week = int(row.season), int(row.week)
        partitions[str(row.game_id)] = "exploratory_eval_2026_w4_w12" if season == 2026 and 4 <= week <= 12 else ("development" if season < 2026 or week <= 3 else "unassigned")
    rec, rush = build_frame(d, partitions, source_shas)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("receiving", rec), ("rushing", rush)):
        pd.DataFrame(rows).to_csv(args.out / f"{name}.csv.gz", index=False, compression="gzip")
        with gzip.open(args.out / f"{name}.json.gz", "wt", encoding="utf-8") as f:
            json.dump(rows, f, separators=(",", ":"), default=str)
            f.write("\n")
    manifest = {"schema":"nfl-historical-tail-features/1","sources":manifests,"rows":{"receiving":len(rec),"rushing":len(rush)},"definitions":{"explosive_reception":"completed reception for at least 20 receiving yards","deep_target":"air yards at least 20","explosive_rush":"designed rush for at least 10 yards","prospective_evaluation":"none; no future labeled games in available sources","2026_w4_w12":"exploratory only, not untouched evaluation"},"cutoff_rule":"all pregame predictors use records whose game_date is strictly earlier than the current game date; same-day games are excluded","limitations":["2025 input is an existing fixture parquet, provenance/license context must be reviewed before external publication","no full routes-run, route participation, separation, individual coverage or measured pressure-time fields are present in nflverse PBP","2026 source currently ends at week 12"]}
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps(manifest["rows"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
