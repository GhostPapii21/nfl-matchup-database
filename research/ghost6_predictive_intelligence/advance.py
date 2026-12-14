"""Finish the ledger gaps that have a real source: Week 14 theses, one holdout, recall receipts.

Does not rewrite the learning ledger and does not place a bet.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from decision import build_slip, classify, evaluate_experiment, mae
from week14 import final_players, grade_queue, latest_pregame_theses, read_box

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "reports"
MARKETS = {"passing_yards", "rushing_yards", "receiving_yards", "receptions"}


def _iso(value: str) -> str:
    return str(value).replace(" ", "T")


def classify_observed(name: str, forecast_at: str, kickoff_at: str, recall_present: bool) -> dict:
    read = classify({
        "player_name": name,
        "forecast_at": _iso(forecast_at),
        "kickoff_at": _iso(kickoff_at),
        "verified_player": True,
        "memory_recall_present": recall_present,
        "injury_status": "unknown",
        "deployment": "primary",
        "explosive_dependent": False,
        "mechanism_compatible": None,
        "mechanism_quality": "missing",
        "opportunity_stable": None,
        "opportunity_quality": "missing",
        "qb_compatible": None,
        "qb_quality": "missing",
        "situational_trust": None,
        "situational_quality": "missing",
        "personnel_stable": None,
        "personnel_quality": "missing",
        "script_robust": None,
        "script_quality": "missing",
        "countermeasure_removes_mechanism": None,
        "countermeasure_quality": "missing",
        "engines": [],
        "market": None,
        "probability": None,
    })
    return {"classification": read["classification"], "reasons": read["reasons"]}


def recall_receipts(ledger_path: Path, graded_rows: list) -> dict:
    if not ledger_path.exists():
        return {"executed": False, "reason": "Ledger file was not in the checkout."}
    import sys
    sys.path.insert(0, str(ROOT))
    from engines.learning_memory import recall

    doc = json.loads(ledger_path.read_text())
    role = {"WR": "receiver", "TE": "tight_end", "RB": "rusher"}
    engine = {"WR": "receiving_yards", "TE": "receiving_yards", "RB": "rushing_yards"}
    receipts = []
    for row in graded_rows:
        hit = next(item for item in row["rows"] if item["match_count"] == 1)
        rec = recall(
            doc,
            engine=engine[hit["position"]],
            subject_role=role[hit["position"]],
            subject_id=hit["gsis"],
            situation=None,
            forecast_at=_iso(hit["forecast_at"]),
            kickoff=_iso(hit["kickoff_at"]),
            features={},
        )
        receipts.append({
            "player": row["player"],
            "recall_id": rec.get("recall_id"),
            "memory_hash": rec.get("memory_hash"),
            "applied": sum(1 for lesson in rec.get("lessons") or [] if lesson.get("disposition") == "applied"),
            "silent_bypass": rec.get("silent_bypass"),
        })
    return {
        "executed": True,
        "persisted": False,
        "applied_total": sum(row["applied"] for row in receipts),
        "receipts": receipts,
        "reason": "Recall ran against the ledger in memory. No lesson was applied, and ledger.json was not rewritten.",
    }


def _week(game_id: str) -> int:
    return int(str(game_id).split("_")[1])


def _projection_rows(results_dir: Path) -> list:
    packed, seen = [], set()
    for path in sorted(results_dir.glob("*.jsonl")):
        if path.name.endswith(".research.jsonl"):
            continue
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("kind") != "player_projection" or row.get("market_type") not in MARKETS:
                continue
            proj = row.get("projection") if isinstance(row.get("projection"), dict) else {}
            actual = row.get("actual") if isinstance(row.get("actual"), dict) else {}
            stamp, kick = proj.get("pulled_utc"), row.get("kickoff_utc")
            try:
                point, observed = float(proj["value"]), float(actual["value"])
            except (TypeError, ValueError, KeyError):
                continue
            if not isinstance(stamp, str) or not isinstance(kick, str) or stamp >= kick:
                continue
            identity = (row.get("game_id"), row.get("player"), row.get("market_type"), round(point, 4))
            if identity in seen:
                continue
            seen.add(identity)
            packed.append({
                "player": row.get("player"),
                "team": row.get("team"),
                "market": row.get("market_type"),
                "point": point,
                "actual": observed,
                "week": _week(row.get("game_id") or ""),
                "game_id": row.get("game_id"),
            })
    return packed


def _rows(results_dir: Path) -> list:
    from week14 import box_key, thesis_key

    projections = defaultdict(list)
    lines = defaultdict(list)
    for path in sorted(results_dir.glob("*.jsonl")):
        if path.name.endswith(".research.jsonl"):
            continue
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            market = row.get("market_type")
            if market not in MARKETS:
                continue
            kick = row.get("kickoff_utc")
            if row.get("kind") == "player_projection":
                proj = row.get("projection") if isinstance(row.get("projection"), dict) else {}
                actual = row.get("actual") if isinstance(row.get("actual"), dict) else {}
                stamp = proj.get("pulled_utc")
                key = thesis_key(row.get("player") or "")
                try:
                    point, center, observed = float(proj["value"]), float(proj["p50"]), float(actual["value"])
                except (TypeError, ValueError, KeyError):
                    continue
                if key is None or not isinstance(stamp, str) or not isinstance(kick, str) or stamp >= kick:
                    continue
                projections[(row.get("game_id"), market, key)].append((row.get("player"), point, center, observed))
            if row.get("kind") == "flagged_prop":
                line_obj = row.get("bet_line") if isinstance(row.get("bet_line"), dict) else {}
                pulled = line_obj.get("pulled_utc")
                key = box_key(row.get("player") or "")
                try:
                    book = float(line_obj.get("value"))
                except (TypeError, ValueError):
                    continue
                if key is None or not isinstance(pulled, str) or not isinstance(kick, str) or pulled >= kick:
                    continue
                lines[(row.get("game_id"), market, key)].append((row.get("player"), book))
    packed = []
    for key, group in projections.items():
        names = {row[0] for row in group}
        books = lines.get(key) or []
        book_names = {row[0] for row in books}
        if len(names) != 1 or len(book_names) != 1:
            continue
        _name, point, center, observed = group[0]
        ordered = sorted(book for _book_name, book in books)
        packed.append({
            "week": _week(key[0]),
            "player": names.pop(),
            "market": key[1],
            "point": point,
            "p50": center,
            "actual": observed,
            "line": ordered[len(ordered) // 2],
        })
    return packed


def run_challenger(results_dir: Path) -> dict:
    packed = _rows(results_dir)
    if not packed:
        return {"executed": False, "reason": "No pregame rows had both a point and a p50."}
    holdout_week = max(row["week"] for row in packed)
    train = [row for row in packed if row["week"] < holdout_week]
    hold = [row for row in packed if row["week"] == holdout_week and row["line"] is not None]
    if not hold or not train:
        return {"executed": False, "reason": "Train or holdout rows with a real line were empty."}

    def metric(rows, field):
        return mae([row[field] - row["actual"] for row in rows])

    experiment = evaluate_experiment({
        "id": "p50_versus_stored_point",
        "hypothesis": "The packet p50 has lower absolute error than the stored point.",
        "baseline_id": "packet_point",
        "train_game_ids": sorted({str(row["week"]) for row in train}),
        "holdout_game_ids": [str(holdout_week)],
        "evaluated": False,
        "recommendation": None,
        "rejection_reason": None,
    }, {
        "holdout_metric": metric(hold, "p50"),
        "baseline_holdout_metric": metric(hold, "point"),
        "market_baseline_metric": metric(hold, "line"),
        "unrelated_regression": False,
        "ablation_done": True,
    })
    return {
        "executed": True,
        "holdout_week": holdout_week,
        "train_rows": len(train),
        "holdout_rows": len(hold),
        "train_point_mae": round(metric(train, "point"), 4),
        "holdout_point_mae": round(metric(hold, "point"), 4),
        "holdout_p50_mae": round(metric(hold, "p50"), 4),
        "holdout_line_mae": round(metric(hold, "line"), 4),
        "recommendation": experiment["recommendation"],
        "rejection_reason": experiment["rejection_reason"],
        "other_hypotheses": "not_executed",
        "note": "One evaluation. The holdout was not scored again. The other nine hypotheses still lack the feature series they need.",
    }


def _sample_sd(values: list) -> float | None:
    if len(values) < 2:
        return None
    mean = sum(values) / len(values)
    var = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
    return var ** 0.5


def _cv(values: list):
    sd = _sample_sd(values)
    if sd is None:
        return None
    mean = sum(values) / len(values)
    if mean == 0:
        return None
    return sd / abs(mean)


def snap_series(rows: list, week_max: int = 13) -> dict:
    """Offense snap share by team and name key. Week 14 is excluded. Ambiguous keys are withheld."""
    from week14 import box_key

    names, values = defaultdict(set), defaultdict(list)
    for row in rows:
        if int(row["week"]) > week_max or float(row.get("offense_snaps") or 0) <= 0:
            continue
        key = box_key(row["player"])
        if key is None:
            continue
        ident = (row["team"], key)
        names[ident].add(row["player"])
        values[ident].append(float(row["offense_pct"]))
    return {ident: series for ident, series in values.items() if len(names[ident]) == 1}


def share_series(rows: list, week_max: int = 13) -> dict:
    """Player share of the team total on games where the book lists them. Ambiguous keys are withheld."""
    from week14 import thesis_key

    buckets = defaultdict(list)
    for row in rows:
        if int(row["week"]) > week_max:
            continue
        buckets[(row["game"], row["team"])].append(row)
    names, values = defaultdict(set), defaultdict(list)
    for (_game, team), group in buckets.items():
        total = sum(float(row["amount"]) for row in group)
        if total <= 0:
            continue
        for row in group:
            key = thesis_key(row["player"])
            if key is None:
                continue
            ident = (team, key)
            names[ident].add(row["player"])
            values[ident].append(float(row["amount"]) / total)
    return {ident: series for ident, series in values.items() if len(names[ident]) == 1}


def fit_error_groups(groups: dict) -> dict:
    """Partial-pool absolute error for n>=2. One game stays unprofiled. Nobody is blacklisted."""
    fit, thin = [], 0
    for (player, team, market), errors in groups.items():
        if len(errors) < 2:
            thin += 1
            continue
        mean = sum(errors) / len(errors)
        sd = _sample_sd(errors)
        fit.append({
            "player": player,
            "team": team,
            "market": market,
            "n": len(errors),
            "mae": round(mean, 3),
            "sd": None if sd is None else round(sd, 3),
        })
    peers = defaultdict(list)
    for row in fit:
        peers[row["market"]].append(row["mae"])
    for row in fit:
        peer_rows = peers[row["market"]]
        peer = sum(peer_rows) / len(peer_rows)
        row["pooled_mae"] = round((row["n"] * row["mae"] + 8 * peer) / (row["n"] + 8), 3)
        row["blacklist"] = False
    return {
        "profiles": fit,
        "insufficient_sample": thin,
        "shrink_k": 8,
        "minimum_games": 2,
        "blacklist": False,
    }


def _read_csv_amounts(path: Path, amount_field: str) -> list:
    import csv

    rows = []
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("is_total") == "true" or row.get("scope") not in ("", "final"):
                continue
            game = row.get("nflverse_game_id") or ""
            parts = game.split("_")
            if len(parts) < 2 or not parts[1].isdigit():
                continue
            try:
                amount = float(row.get(amount_field) or 0)
            except ValueError:
                continue
            rows.append({
                "game": game,
                "week": int(parts[1]),
                "team": row.get("team_abbr"),
                "player": row.get("player"),
                "amount": amount,
            })
    return rows


def _read_snaps(path: Path) -> list:
    import pyarrow.parquet as pq

    table = pq.read_table(path, columns=["week", "player", "team", "offense_snaps", "offense_pct"])
    columns = table.to_pydict()
    return [
        {
            "week": columns["week"][index],
            "player": columns["player"][index],
            "team": columns["team"][index],
            "offense_snaps": columns["offense_snaps"][index],
            "offense_pct": columns["offense_pct"][index],
        }
        for index in range(table.num_rows)
    ]


def _passer_keys(path: Path, week_max: int = 13) -> dict:
    from week14 import thesis_key

    best = {}
    for row in _read_csv_amounts(path, "att"):
        if row["week"] > week_max:
            continue
        key = thesis_key(row["player"])
        if key is None:
            continue
        ident = (row["game"], row["team"])
        current = best.get(ident)
        if current is None or row["amount"] > current[0]:
            best[ident] = (row["amount"], key)
    return {ident: key for ident, (_amount, key) in best.items()}


def _receiver_history(path: Path, week_max: int = 13) -> dict:
    from week14 import thesis_key

    found = defaultdict(set)
    for row in _read_csv_amounts(path, "tar"):
        if row["week"] > week_max:
            continue
        key = thesis_key(row["player"])
        if key is None:
            continue
        found[(row["team"], key)].add((row["week"], row["game"]))
    return {ident: sorted(games) for ident, games in found.items()}


def qb_error_split(observations: list, passers: dict, history: dict) -> dict:
    """Receiving-yard errors when the passer differs from the earlier modal passer. Not a rule."""
    from week14 import thesis_key

    backup, usual, skipped = [], [], 0
    for obs in observations:
        if obs["market"] != "receiving_yards":
            continue
        key = thesis_key(obs["player"])
        if key is None:
            skipped += 1
            continue
        priors = []
        for week, game in history.get((obs["team"], key), []):
            if week >= obs["week"]:
                continue
            passer = passers.get((game, obs["team"]))
            if passer is not None:
                priors.append(passer)
        if len(priors) < 2:
            skipped += 1
            continue
        modal = Counter(priors).most_common(1)[0][0]
        passer = passers.get((obs["game_id"], obs["team"]))
        if passer is None:
            skipped += 1
            continue
        (backup if passer != modal else usual).append(abs(obs["point"] - obs["actual"]))

    def cell(errors):
        if not errors:
            return {"n": 0, "mae": None}
        return {"n": len(errors), "mae": round(sum(errors) / len(errors), 3)}

    status = "descriptive" if len(backup) >= 8 and len(usual) >= 8 else "insufficient_sample"
    return {
        "status": status,
        "usual_passer": cell(usual),
        "different_passer": cell(backup),
        "skipped": skipped,
        "note": "Compared with the passer who had the most attempts on earlier games. Not a promotion and not a blacklist.",
    }


def _cv_split(profiles: list, field: str, market: str) -> dict:
    rows = [row for row in profiles if row["market"] == market and row.get(field) is not None]
    if len(rows) < 16:
        return {"status": "insufficient_sample", "market": market, "field": field, "n": len(rows)}
    ordered = sorted(rows, key=lambda row: row[field])
    mid = len(ordered) // 2
    low, high = ordered[:mid], ordered[mid:]

    def mean(group):
        return round(sum(row["pooled_mae"] for row in group) / len(group), 3)

    return {
        "status": "descriptive",
        "market": market,
        "field": field,
        "low_n": len(low),
        "high_n": len(high),
        "low_pooled_mae": mean(low),
        "high_pooled_mae": mean(high),
        "note": "A difference here describes these rows. It does not change a class and it does not blacklist a player.",
    }


def _default_books() -> dict:
    snaps = ROOT / "data/historical/nflverse/snaps_2026_pulled_20261214T1457Z.parquet"
    books = ROOT / "data/gamebooks/2026/combined"
    return {
        "snaps": snaps if snaps.exists() else None,
        "receiving": books / "receiving.csv" if (books / "receiving.csv").exists() else None,
        "rushing": books / "rushing.csv" if (books / "rushing.csv").exists() else None,
        "passing": books / "passing.csv" if (books / "passing.csv").exists() else None,
    }


def outcome_reliability(results_dir: Path, books: dict | None = None) -> dict:
    from week14 import thesis_key

    if books is None:
        books = _default_books()
    series = defaultdict(list)
    observations = []
    for row in _projection_rows(results_dir):
        series[(row["player"], row["team"], row["market"])].append(abs(row["point"] - row["actual"]))
        observations.append(row)
    fitted = fit_error_groups(series)
    snaps = share = carries = None
    snap_note = "Snap file was not in the checkout."
    if books.get("snaps"):
        snaps = snap_series(_read_snaps(books["snaps"]))
        snap_note = "Offense snap share from the nflverse snap file, weeks 1-13. Week 14 snaps were not used. A name shared by two players on the same team was withheld."
    if books.get("receiving"):
        share = share_series(_read_csv_amounts(books["receiving"], "tar"))
    if books.get("rushing"):
        carries = share_series(_read_csv_amounts(books["rushing"], "att"))
    for row in fitted["profiles"]:
        ident = (row["team"], thesis_key(row["player"]) or ("", ""))
        row["snap_cv"] = None if snaps is None else (None if _cv(snaps.get(ident) or []) is None else round(_cv(snaps.get(ident) or []), 3))
        row["target_share_cv"] = None if share is None else (None if _cv(share.get(ident) or []) is None else round(_cv(share.get(ident) or []), 3))
        row["carry_share_cv"] = None if carries is None else (None if _cv(carries.get(ident) or []) is None else round(_cv(carries.get(ident) or []), 3))
        row["snap_games"] = 0 if snaps is None else len(snaps.get(ident) or [])
        row["target_games"] = 0 if share is None else len(share.get(ident) or [])
        row["carry_games"] = 0 if carries is None else len(carries.get(ident) or [])
    qb = {"status": "incomplete", "note": "Passing or receiving book was not in the checkout."}
    if books.get("passing") and books.get("receiving"):
        qb = qb_error_split(observations, _passer_keys(books["passing"]), _receiver_history(books["receiving"]))
    profiles = fitted["profiles"]
    return {
        "profiles": len(profiles),
        "insufficient_sample": fitted["insufficient_sample"],
        "shrink_k": fitted["shrink_k"],
        "minimum_games": fitted["minimum_games"],
        "blacklist": False,
        "snap_variability": "measured" if snaps is not None else "incomplete",
        "target_share_variability": "measured" if share is not None else "incomplete",
        "carry_share_variability": "measured" if carries is not None else "incomplete",
        "profiles_with_snap_cv": sum(1 for row in profiles if row.get("snap_cv") is not None),
        "profiles_with_target_cv": sum(1 for row in profiles if row.get("target_share_cv") is not None),
        "profiles_with_carry_cv": sum(1 for row in profiles if row.get("carry_share_cv") is not None),
        "snap_note": snap_note,
        "share_note": "Target and carry shares use games on the official book through week 13. A zero that the book omitted is not in the series.",
        "qb_dependency": qb,
        "snap_cv_vs_error": _cv_split(profiles, "snap_cv", "receiving_yards"),
        "target_cv_vs_error": _cv_split(profiles, "target_share_cv", "receiving_yards"),
        "unmeasured": {
            "route_participation": "The snap file and official books do not contain a route count.",
            "pressure": "No pressure series was joined.",
            "coverage": "No coverage chart was joined.",
            "game_script": "Script weights were not recomputed in this pass.",
            "injury_return": "No injury-return workload series was joined.",
            "explosive": "No explosive-play rate was joined.",
            "third_down": "Down-and-distance text was not parsed into a rate.",
            "fourth_quarter": "Clock text was not parsed into a rate.",
        },
        "note": "Pooled absolute error uses two or more pregame forecast games and shrinks toward the market mean with k=8. One game is not a profile. No player is blacklisted.",
        "examples": sorted(profiles, key=lambda row: (-row["n"], row["player"], row["market"]))[:8],
        "rows": sorted(profiles, key=lambda row: (row["market"], row["team"] or "", row["player"] or "")),
    }


def monday_decision(theses: dict) -> dict:
    doc = theses.get("2026_14_PIT_JAX")
    if doc is None:
        return {"status": "missing", "text": "No pregame thesis for Pittsburgh at Jacksonville."}
    reads = [classify_observed(player["name"], doc["created_at"], doc["kickoff_ts"], True) for player in doc["players"]]
    plan = build_slip({
        "candidates": [],
        "requested_legs": 5,
        "spending_limit": None,
        "proposed_stake": None,
        "prior_loss": False,
        "joint_pack": None,
        "combined_american": None,
    })
    return {
        "game_id": "2026_14_PIT_JAX",
        "forecast_at": doc["created_at"],
        "kickoff_at": doc["kickoff_ts"],
        "players": len(doc["players"]),
        "classes": dict(Counter(read["classification"] for read in reads)),
        "slip": plan["status"],
        "text": plan["text"],
        "prices": "Direct book quotes exist on the Monday board. They were not refreshed for this run and the thesis has no probability band, so no expected value was computed.",
    }


def main():
    theses = latest_pregame_theses(ROOT / "data/historical/blueprint_ledger/theses/2026_wk14")
    boxes = {}
    for path in sorted((ROOT / "data/historical/pbp_log/2026/wk14").glob("*.espn.json.gz")):
        game_id = path.name.split(".espn")[0]
        boxes[game_id] = final_players(read_box(path))
    graded = grade_queue(theses, boxes)
    for row in graded:
        hit = next((item for item in row["rows"] if item["match_count"] == 1), None)
        if hit is None:
            row["classification"] = None
            continue
        row["classification"] = classify_observed(row["player"], hit["forecast_at"], hit["kickoff_at"], True)["classification"]
        row["classification_reason"] = "The name matched, but injury clearance was not refreshed and the thesis has no measured mechanism or opportunity gate."
    OUT.mkdir(exist_ok=True)
    (OUT / "week14_grades.json").write_text(json.dumps({
        "schema": "ghost6-week14-grades/1",
        "source": "latest pregame blueprint thesis joined to STATUS_FINAL ESPN box scores",
        "final_games": len(boxes),
        "players": graded,
    }, indent=1) + "\n")
    (OUT / "recall_receipts.json").write_text(json.dumps(
        recall_receipts(ROOT / "research/learning_memory/ledger.json", [row for row in graded if row["graded"]]),
        indent=1,
    ) + "\n")
    (OUT / "challenger.json").write_text(json.dumps(run_challenger(ROOT / "grading/results"), indent=1) + "\n")
    (OUT / "reliability.json").write_text(json.dumps(outcome_reliability(ROOT / "grading/results"), indent=1) + "\n")
    (OUT / "monday_decision.json").write_text(json.dumps(monday_decision(theses), indent=1) + "\n")
    brief = []
    for row in graded:
        markets = []
        for item in row["rows"]:
            if item["match_count"] != 1:
                continue
            for market in item["markets"]:
                if market["actual"] is not None:
                    markets.append(f"{market['market']} {market['forecast']:.1f} vs {market['actual']:.0f} ({market['error']:+.1f})")
        brief.append({"player": row["player"], "graded": row["graded"], "class": row.get("classification"), "markets": markets, "reason": row["reason"]})
    print(json.dumps(brief, indent=1))


if __name__ == "__main__":
    main()
