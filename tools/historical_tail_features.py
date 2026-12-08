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


def _num(s):
    # Preserve unavailable measurements as NA. A missing air-yard or yardage
    # value is not evidence of a zero-yard / short / non-explosive play.
    return pd.to_numeric(s, errors="coerce")


def build_frame(frame: pd.DataFrame, partition_by_game: dict[str, str], source_shas: dict[int, str] | str) -> tuple[list[dict], list[dict]]:
    missing = REQ - set(frame.columns)
    if missing:
        raise ValueError(f"PBP schema missing required columns: {sorted(missing)}")
    d = frame.copy()
    d["game_date"] = pd.to_datetime(d.game_date, errors="coerce", utc=True)
    d = d[d.game_id.notna() & d.game_date.notna()].copy()
    for c in ("week", "season", "pass_attempt", "complete_pass", "rush_attempt", "receiving_yards", "rushing_yards", "air_yards", "yards_after_catch", "pass_touchdown", "rush_touchdown", "qb_scramble", "qb_kneel"):
        if c not in d: d[c] = pd.NA
        d[c] = _num(d[c])
    d["is_target"] = d.receiver_player_id.notna() & (d.play_type.eq("pass") | d.pass_attempt.eq(1) | d.complete_pass.eq(1))
    rec = d[d.is_target].copy()
    rec["player_id"] = rec.receiver_player_id.astype(str)
    rec["rec_yards_label"] = rec.receiving_yards
    rec["receptions_label"] = rec.complete_pass
    rec["explosive_receptions_label"] = pd.Series(pd.NA, index=rec.index, dtype="Int64")
    known_incomplete = rec.complete_pass.eq(0)
    rec.loc[known_incomplete, "explosive_receptions_label"] = 0
    known_complete_yards = rec.complete_pass.eq(1) & rec.receiving_yards.notna()
    rec.loc[known_complete_yards, "explosive_receptions_label"] = rec.loc[known_complete_yards, "receiving_yards"].ge(20).astype(int)
    rec["deep_targets_label"] = rec.air_yards.ge(20).astype("Int64").where(rec.air_yards.notna(), pd.NA)
    rec["explosive_targets_label"] = pd.Series(pd.NA, index=rec.index, dtype="Int64")
    explosive_target_known = rec.deep_targets_label.eq(1).fillna(False) | rec.explosive_receptions_label.eq(1).fillna(False)
    explosive_target_zero = rec.deep_targets_label.eq(0).fillna(False) & rec.explosive_receptions_label.eq(0).fillna(False)
    rec.loc[explosive_target_known, "explosive_targets_label"] = 1
    rec.loc[explosive_target_zero, "explosive_targets_label"] = 0
    rec["rec_td_label"] = _num(rec.get("pass_touchdown", pd.Series(0, index=rec.index)))
    rec["yac_label"] = rec.yards_after_catch
    group_keys = ["game_id", "game_date", "season", "week", "posteam", "defteam", "player_id"]
    known_sum = lambda x: x.sum(min_count=1)
    rec_agg = rec.groupby(group_keys, dropna=False).agg(
        targets_label=("is_target", "size"), receptions_label=("receptions_label", known_sum), receiving_yards_label=("rec_yards_label", known_sum),
        explosive_receptions_label=("explosive_receptions_label", known_sum), deep_targets_label=("deep_targets_label", known_sum),
        deep_targets_observed_n=("deep_targets_label", "count"), explosive_targets_label=("explosive_targets_label", known_sum),
        explosive_targets_observed_n=("explosive_targets_label", "count"), rec_td_label=("rec_td_label", known_sum), yac_label=("yac_label", known_sum),
        air_yards_total_label=("air_yards", known_sum), air_yards_observed_n=("air_yards", "count"),
        completed_targets_observed_n=("complete_pass", "count"), receiving_yards_observed_n=("rec_yards_label", "count"),
    ).reset_index()
    team_targets = rec_agg.groupby(["game_id", "team" if "team" in rec_agg else "posteam"], dropna=False).targets_label.sum()
    rec_agg["team_targets_label"] = rec_agg.apply(lambda r: team_targets.get((r.game_id, r.posteam), 0), axis=1)
    rec_agg["target_share_label"] = rec_agg.targets_label / rec_agg.team_targets_label.where(rec_agg.team_targets_label.gt(0))
    rec_agg["deep_target_share_known_label"] = rec_agg.deep_targets_label / rec_agg.deep_targets_observed_n.where(rec_agg.deep_targets_observed_n.gt(0))
    rec_agg["explosive_target_frequency_known_label"] = rec_agg.explosive_targets_label / rec_agg.explosive_targets_observed_n.where(rec_agg.explosive_targets_observed_n.gt(0))
    rec_agg["yards_per_target_known_label"] = rec_agg.receiving_yards_label / rec_agg.receiving_yards_observed_n.where(rec_agg.receiving_yards_observed_n.gt(0))
    rec_agg["yards_per_reception_label"] = rec_agg.receiving_yards_label / rec_agg.receptions_label.where(rec_agg.receptions_label.gt(0))
    rec_agg = rec_agg.rename(columns={"posteam":"team", "defteam":"opponent"})

    all_rush = d[d.rusher_player_id.notna() & d.rush_attempt.eq(1)].copy()
    all_rush["player_id"] = all_rush.rusher_player_id.astype(str)
    has_rush_classification = "qb_scramble" in frame.columns and "qb_kneel" in frame.columns
    all_rush["scramble_flag"] = all_rush.qb_scramble.eq(1).astype("Int64").where(all_rush.qb_scramble.notna(), pd.NA)
    all_rush["kneel_flag"] = all_rush.qb_kneel.eq(1).astype("Int64").where(all_rush.qb_kneel.notna(), pd.NA)
    if has_rush_classification:
        all_rush["designed_flag"] = ((all_rush.scramble_flag.eq(0) & all_rush.kneel_flag.eq(0))).astype("Int64").where(all_rush.scramble_flag.notna() & all_rush.kneel_flag.notna(), pd.NA)
    else:
        all_rush["designed_flag"] = pd.Series(pd.NA, index=all_rush.index, dtype="Int64")
    all_rush["explosive_rush_label"] = all_rush.rushing_yards.ge(10).astype("Int64").where(all_rush.rushing_yards.notna(), pd.NA)
    all_rush["rush_td_label"] = _num(all_rush.rush_touchdown)
    all_agg = all_rush.groupby(group_keys, dropna=False).agg(
        total_rush_attempts_label=("rush_attempt", "size"), scrambles_label=("scramble_flag", known_sum), kneels_label=("kneel_flag", known_sum),
        designed_rushes_label=("designed_flag", known_sum), rushing_yards_label=("rushing_yards", known_sum),
        designed_rush_classified_n=("designed_flag", "count"), total_explosive_rushes_label=("explosive_rush_label", known_sum), rush_td_label=("rush_td_label", known_sum),
    ).reset_index()
    designed = all_rush[all_rush.designed_flag.eq(1).fillna(False)].copy()
    designed["explosive_designed_rush_label"] = designed.rushing_yards.ge(10).astype("Int64").where(designed.rushing_yards.notna(), pd.NA)
    designed_agg = designed.groupby(group_keys, dropna=False).agg(
        designed_rushing_yards_label=("rushing_yards", known_sum), explosive_rushes_label=("explosive_designed_rush_label", known_sum),
        designed_rush_yards_observed_n=("rushing_yards", "count"),
    ).reset_index()
    run_agg = all_agg.merge(designed_agg, on=group_keys, how="left")
    run_agg.loc[run_agg.designed_rush_classified_n.ne(run_agg.total_rush_attempts_label), "designed_rushes_label"] = pd.NA
    run_agg.loc[run_agg.designed_rush_classified_n.ne(run_agg.total_rush_attempts_label), "designed_rushing_yards_label"] = pd.NA
    run_agg.loc[run_agg.designed_rush_classified_n.ne(run_agg.total_rush_attempts_label), "explosive_rushes_label"] = pd.NA
    for field, target in (("run_location", "run_location_counts_label_json"), ("run_gap", "run_gap_counts_label_json")):
        if field in frame.columns:
            counts = designed.groupby(group_keys, dropna=False)[field].apply(
                lambda values: json.dumps(values.dropna().astype(str).value_counts().sort_index().to_dict(), sort_keys=True)).rename(target).reset_index()
            run_agg = run_agg.merge(counts, on=group_keys, how="left")
        else:
            run_agg[target] = None
    team_rushes = run_agg.groupby(["game_id", "posteam"], dropna=False).total_rush_attempts_label.sum()
    run_agg["team_rush_attempts_label"] = run_agg.apply(lambda r: team_rushes.get((r.game_id, r.posteam), 0), axis=1)
    run_agg["rush_attempt_share_label"] = run_agg.total_rush_attempts_label / run_agg.team_rush_attempts_label.where(run_agg.team_rush_attempts_label.gt(0))
    team_designed = run_agg.groupby(["game_id", "posteam"], dropna=False).designed_rushes_label.sum(min_count=1)
    run_agg["team_designed_rushes_label"] = run_agg.apply(lambda r: team_designed.get((r.game_id, r.posteam)), axis=1)
    run_agg["designed_carry_share_label"] = run_agg.designed_rushes_label / run_agg.team_designed_rushes_label.where(run_agg.team_designed_rushes_label.gt(0))
    run_agg["explosive_rush_frequency_label"] = run_agg.explosive_rushes_label / run_agg.designed_rush_yards_observed_n.where(run_agg.designed_rush_yards_observed_n.gt(0))
    run_agg = run_agg.rename(columns={"posteam":"team", "defteam":"opponent"})

    if isinstance(source_shas, str): source_shas = {int(s): source_shas for s in d.season.dropna().unique()}
    rec_rows = _add_pregame(rec_agg, "receiving", partition_by_game, source_shas)
    run_rows = _add_pregame(run_agg, "rushing", partition_by_game, source_shas)
    return rec_rows, run_rows


def _add_pregame(agg: pd.DataFrame, kind: str, partitions: dict[str, str], source_shas: dict[int, str]) -> list[dict]:
    if agg.empty: return []
    sort = agg.sort_values(["game_date", "game_id", "player_id"])
    stat_cols = (["targets_label", "receptions_label", "receiving_yards_label", "explosive_receptions_label", "deep_targets_label", "deep_target_share_known_label", "explosive_targets_label", "explosive_target_frequency_known_label", "target_share_label", "yards_per_target_known_label", "yards_per_reception_label", "rec_td_label", "yac_label", "air_yards_total_label"] if kind == "receiving" else ["designed_rushes_label", "total_rush_attempts_label", "scrambles_label", "kneels_label", "designed_carry_share_label", "rushing_yards_label", "designed_rushing_yards_label", "explosive_rushes_label", "explosive_rush_frequency_label", "rush_td_label"])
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
            result["pregame_player_involvement_games_last5_n"] = min(5, len(prev))
            result["pregame_player_involvement_games_last10_n"] = len(prev)
            result["pregame_window_definition"] = "last games with at least one target" if kind == "receiving" else "last games with at least one rush attempt"
            for stat in stat_cols:
                recent5 = [x[stat] for x in prev[-5:] if x[stat] is not None and not pd.isna(x[stat])]
                recent10 = [x[stat] for x in prev if x[stat] is not None and not pd.isna(x[stat])]
                vals = [float(v) for v in recent10]
                result[f"pregame_{stat}_last5_n"] = len(recent5)
                result[f"pregame_{stat}_last10_n"] = len(recent10)
                result[f"pregame_{stat}_last5_mean"] = sum(float(v) for v in recent5) / len(recent5) if recent5 else None
                result[f"pregame_{stat}_last10_mean"] = sum(vals) / len(vals) if vals else None
                allowed_vals = [float(x[stat]) for x in team_prev]
                result[f"pregame_opp_{stat}_allowed_last5_mean"] = sum(allowed_vals[-5:]) / len(allowed_vals[-5:]) if allowed_vals else None
                result[f"pregame_opp_{stat}_allowed_last5_n"] = len(allowed_vals[-5:])
                league_vals = [float(x[stat]) for x in league_prev]
                lmean = sum(league_vals) / len(league_vals) if league_vals else None
                result[f"pregame_league_{stat}_mean"] = lmean
                result[f"pregame_opp_{stat}_league_normalized_ratio"] = (result[f"pregame_opp_{stat}_allowed_last5_mean"] / lmean if lmean and result[f"pregame_opp_{stat}_allowed_last5_mean"] is not None else None)
            result.update(route_participation="UNAVAILABLE_FROM_PBP", snap_share="UNAVAILABLE_FROM_PBP_FEATURES", separation="UNAVAILABLE", individual_coverage="UNAVAILABLE", coverage_shell="UNAVAILABLE", pressure_context="UNAVAILABLE_FROM_PBP_FEATURES")
            result = {key: (None if pd.isna(value) else value) for key, value in result.items()}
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
        provenance_path = path.with_suffix(path.suffix + ".provenance.json")
        provenance = json.loads(provenance_path.read_text()) if provenance_path.exists() else {}
        manifests.append({
            "year": year, "status": status, "path": str(path.relative_to(ROOT)),
            "source_url": provenance.get("source_url"), "publisher": provenance.get("publisher"),
            "license": provenance.get("license"),
            "provenance_path": str(provenance_path.relative_to(ROOT)) if provenance_path.exists() else None,
            "upstream_retrieved_at": provenance.get("pulled_utc") or provenance.get("retrieved_utc") or provenance.get("pulled_et") or "UNKNOWN",
            "data_through_week": max((int(x) for x in frame.week.dropna().unique()), default=None),
            "sha256": digest(path), "rows": len(frame),
            "seasons": sorted(int(x) for x in frame.season.dropna().unique()),
        })
    if not frames: raise SystemExit("No usable PBP source input")
    d = pd.concat(frames, ignore_index=True, sort=False)
    partitions = {}
    for row in d[["game_id", "season", "week"]].drop_duplicates().itertuples(index=False):
        season, week = int(row.season), int(row.week)
        partitions[str(row.game_id)] = "exploratory_eval_2026_w4_w12" if season == 2026 and 4 <= week <= 12 else ("development" if season < 2026 or week <= 3 else "unassigned")
    rec, rush = build_frame(d, partitions, source_shas)
    args.out.mkdir(parents=True, exist_ok=True)
    artifact_manifest = {}
    for name, rows in (("receiving", rec), ("rushing", rush)):
        csv_path, json_path = args.out / f"{name}.csv.gz", args.out / f"{name}.json.gz"
        pd.DataFrame(rows).to_csv(csv_path, index=False, compression="gzip")
        with gzip.open(json_path, "wt", encoding="utf-8") as f:
            json.dump(rows, f, separators=(",", ":"), default=str, allow_nan=False)
            f.write("\n")
        artifact_manifest[name] = {
            "csv_gz": {"path": csv_path.name, "bytes": csv_path.stat().st_size, "sha256": digest(csv_path)},
            "json_gz": {"path": json_path.name, "bytes": json_path.stat().st_size, "sha256": digest(json_path)},
        }
    manifest = {"schema":"nfl-historical-tail-features/2","sources":manifests,"rows":{"receiving":len(rec),"rushing":len(rush)},"artifacts":artifact_manifest,"definitions":{"explosive_reception":"completed reception for at least 20 receiving yards","deep_target":"air yards at least 20","explosive_rush":"explicitly classified designed rush for at least 10 yards; unavailable when source classifications are missing","scrambles_and_kneels":"kept separate from designed rushes when source flags are present","prospective_evaluation":"none; no future labeled games in available sources","2026_w4_w12":"exploratory only, not untouched evaluation"},"cutoff_rule":"all pregame predictors use records whose game_date is strictly earlier than the current game date; same-day games are excluded","limitations":["2025 input is an existing repository fixture parquet with no verified upstream provenance or license context","2024 input has no adjacent source provenance sidecar","no full routes-run, route participation, separation, individual coverage or measured pressure-time fields are present in nflverse PBP","snapshot data currently ends at week 12; verify official final status before treating as latest"]}
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps(manifest["rows"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
