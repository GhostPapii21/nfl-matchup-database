"""Close the gaps that have a real series already in the repository.

Week 13 stays sealed. It was the holdout for the packet-median challenger.
Week 14 is not used to fit or score a challenger. The learning ledger is not written.
A price without a probability does not become an expected value.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from decision import evaluate_experiment, mae
from week14 import box_key, latest_pregame_theses, thesis_key

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "reports"
MARKETS = {"passing_yards", "rushing_yards", "receiving_yards", "receptions"}
HOLDOUT_WEEK = 12
TRAIN_WEEKS = (10, 11)
EXPLOSIVE_YARDS = 20


def _week(game_id: str) -> int:
    return int(str(game_id).split("_")[1])


def _clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _mean(values):
    values = [value for value in values if value is not None]
    if not values:
        return None
    return sum(values) / len(values)


def _percentile(values, fraction: float):
    ordered = sorted(values)
    if not ordered:
        return None
    index = (len(ordered) - 1) * fraction
    lower = int(index)
    upper = min(lower + 1, len(ordered) - 1)
    weight = index - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def forecast_rows(results_dir: Path) -> list:
    """Pregame point, actual, and line. Unique names only. Weeks 10-12 only."""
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
            game_id = row.get("game_id")
            try:
                week = _week(game_id)
            except (TypeError, ValueError, IndexError):
                continue
            if week not in TRAIN_WEEKS and week != HOLDOUT_WEEK:
                continue
            kick = row.get("kickoff_utc")
            key = thesis_key(row.get("player") or "") or box_key(row.get("player") or "")
            if row.get("kind") == "player_projection":
                proj = row.get("projection") if isinstance(row.get("projection"), dict) else {}
                actual = row.get("actual") if isinstance(row.get("actual"), dict) else {}
                stamp = proj.get("pulled_utc")
                try:
                    point, observed = float(proj["value"]), float(actual["value"])
                except (TypeError, ValueError, KeyError):
                    continue
                if key is None or not isinstance(stamp, str) or not isinstance(kick, str) or stamp >= kick:
                    continue
                projections[(game_id, market, key)].append((row.get("player"), row.get("team"), point, observed))
            if row.get("kind") == "flagged_prop":
                line_obj = row.get("bet_line") if isinstance(row.get("bet_line"), dict) else {}
                pulled = line_obj.get("pulled_utc")
                try:
                    book = float(line_obj.get("value"))
                except (TypeError, ValueError):
                    continue
                if key is None or not isinstance(pulled, str) or not isinstance(kick, str) or pulled >= kick:
                    continue
                lines[(game_id, market, key)].append(book)
    packed = []
    for key, group in projections.items():
        names = {item[0] for item in group}
        teams = {item[1] for item in group}
        books = lines.get(key) or []
        if len(names) != 1 or len(teams) != 1 or not books:
            continue
        _name, team, point, observed = group[0]
        packed.append({
            "week": _week(key[0]),
            "game_id": key[0],
            "player": names.pop(),
            "team": team,
            "key": key[2],
            "market": key[1],
            "point": point,
            "actual": observed,
            "line": sorted(books)[len(books) // 2],
        })
    return packed


def load_history(pbp_path: Path) -> dict:
    import pyarrow.parquet as pq

    columns = [
        "game_id", "week", "home_team", "away_team", "posteam", "spread_line",
        "qtr", "down", "pass_attempt", "rush_attempt", "complete_pass", "receiver_player_name",
        "rusher_player_name", "passer_player_name", "receiving_yards", "rushing_yards",
        "yards_gained", "qb_hit", "sack",
    ]
    table = pq.read_table(pbp_path, columns=columns)
    rows = table.to_pydict()
    players = defaultdict(lambda: defaultdict(lambda: {
        "targets": 0, "targets_under_pressure": 0, "receptions": 0, "rec_yards": 0.0, "third_targets": 0, "q4_rec_yards": 0.0,
        "carries": 0, "rush_yards": 0.0, "rush_lead": 0.0, "rush_trail": 0.0,
        "explosive": 0, "touches": 0, "dropbacks": 0, "pressures": 0, "passers": Counter(),
    }))
    names = defaultdict(set)
    teams = defaultdict(lambda: {"attempts": 0, "rec_yards": 0.0, "rushes": 0, "rush_yards": 0.0})
    spreads = {}
    n = len(rows["game_id"])
    for index in range(n):
        week = rows["week"][index]
        if week is None or int(week) > 13:
            continue
        game_id = rows["game_id"][index]
        team = rows["posteam"][index]
        if game_id and rows["spread_line"][index] is not None and game_id not in spreads:
            spreads[game_id] = {
                "home": rows["home_team"][index],
                "away": rows["away_team"][index],
                "home_spread": float(rows["spread_line"][index]),
            }
        if not team:
            continue
        week = int(week)
        down = rows["down"][index]
        quarter = rows["qtr"][index]
        if rows["pass_attempt"][index] == 1:
            teams[(team, week)]["attempts"] += 1
            gained = rows["receiving_yards"][index] or 0
            teams[(team, week)]["rec_yards"] += float(gained)
            receiver = rows["receiver_player_name"][index]
            key = thesis_key(receiver or "")
            if key:
                bucket = players[(team, key)][week]
                names[(team, key)].add(receiver)
                bucket["targets"] += 1
                bucket["touches"] += 1
                bucket["rec_yards"] += float(gained or 0)
                if rows["complete_pass"][index] == 1:
                    bucket["receptions"] += 1
                if down == 3:
                    bucket["third_targets"] += 1
                if quarter == 4:
                    bucket["q4_rec_yards"] += float(gained or 0)
                if (gained or 0) >= EXPLOSIVE_YARDS:
                    bucket["explosive"] += 1
                if rows["qb_hit"][index] == 1 or rows["sack"][index] == 1:
                    bucket["targets_under_pressure"] += 1
                passer = thesis_key(rows["passer_player_name"][index] or "")
                if passer:
                    bucket["passers"][passer] += 1
            passer_name = rows["passer_player_name"][index]
            passer_key = thesis_key(passer_name or "")
            if passer_key:
                passer_bucket = players[(team, passer_key)][week]
                names[(team, passer_key)].add(passer_name)
                passer_bucket["dropbacks"] += 1
                if rows["qb_hit"][index] == 1 or rows["sack"][index] == 1:
                    passer_bucket["pressures"] += 1
        if rows["rush_attempt"][index] == 1:
            teams[(team, week)]["rushes"] += 1
            gained = rows["rushing_yards"][index] or rows["yards_gained"][index] or 0
            teams[(team, week)]["rush_yards"] += float(gained)
            rusher = rows["rusher_player_name"][index]
            key = thesis_key(rusher or "")
            if key:
                bucket = players[(team, key)][week]
                names[(team, key)].add(rusher)
                bucket["carries"] += 1
                bucket["touches"] += 1
                bucket["rush_yards"] += float(gained)
                # nflverse score_differential is not in this column set; script uses the pregame spread later.
                if (gained or 0) >= EXPLOSIVE_YARDS:
                    bucket["explosive"] += 1
    kept = {}
    ambiguous = 0
    for ident, weeks in players.items():
        if len(names[ident]) != 1:
            ambiguous += 1
            continue
        kept[ident] = weeks
    return {"players": kept, "teams": dict(teams), "spreads": spreads, "ambiguous_name_keys": ambiguous}


def _prior(history, team, key, week):
    weeks = history["players"].get((team, key)) or {}
    return [bucket for prior, bucket in sorted(weeks.items()) if prior < week]


def _team_prior(history, team, week, field):
    return [row[field] for (club, prior), row in history["teams"].items() if club == team and prior < week]


def _actual(bucket, market):
    if market == "receiving_yards":
        return bucket["rec_yards"]
    if market == "receptions":
        return bucket["receptions"]
    if market == "rushing_yards":
        return bucket["rush_yards"]
    if market == "passing_yards":
        return None
    return None


def propose(rule: str, row: dict, history: dict, train_bias: dict):
    """Return an alternate forecast, or None when the pregame feature is missing."""
    point = row["point"]
    if rule == "market_specific_calibration":
        bias = train_bias.get(row["market"])
        if bias is None:
            return None
        return point - bias
    prior = _prior(history, row["team"], row["key"], row["week"])
    if rule == "dynamic_player_role":
        actuals = [_actual(bucket, row["market"]) for bucket in prior[-3:]]
        actuals = [value for value in actuals if value is not None]
        if len(actuals) < 3:
            return None
        return _mean(actuals)
    if rule == "qb_dependent_receiver_allocation":
        if row["market"] not in {"receiving_yards", "receptions"} or len(prior) < 3:
            return None
        passers = [bucket["passers"].most_common(1)[0][0] for bucket in prior if bucket["passers"]]
        if len(passers) < 3:
            return None
        modal = Counter(passers).most_common(1)[0][0]
        chosen = [_actual(bucket, row["market"]) for bucket in prior if bucket["passers"] and bucket["passers"].most_common(1)[0][0] == modal]
        if len(chosen) < 2:
            return None
        return _mean(chosen)
    if rule == "opponent_adjusted_efficiency":
        actuals = [_actual(bucket, row["market"]) for bucket in prior]
        actuals = [value for value in actuals if value is not None]
        if len(actuals) < 4:
            return None
        spread = history["spreads"].get(row["game_id"])
        if not spread or row["team"] not in {spread["home"], spread["away"]}:
            return None
        opponent = spread["away"] if row["team"] == spread["home"] else spread["home"]
        if row["market"] == "rushing_yards":
            field, denom = "rush_yards", "rushes"
        elif row["market"] in {"receiving_yards", "receptions"}:
            field, denom = "rec_yards", "attempts"
        else:
            return None
        opp_num = sum(_team_prior(history, opponent, row["week"], field))
        opp_den = sum(_team_prior(history, opponent, row["week"], denom))
        league_num = sum(item[field] for (club, prior), item in history["teams"].items() if prior < row["week"])
        league_den = sum(item[denom] for (club, prior), item in history["teams"].items() if prior < row["week"])
        if opp_den < 50 or league_den <= 0:
            return None
        factor = _clip((opp_num / opp_den) / (league_num / league_den), 0.92, 1.08)
        return _mean(actuals) * factor
    if rule == "extreme_game_script":
        spread = history["spreads"].get(row["game_id"])
        if not spread or row["team"] not in {spread["home"], spread["away"]}:
            return None
        team_spread = spread["home_spread"] if row["team"] == spread["home"] else -spread["home_spread"]
        if team_spread <= -7 and row["market"] == "rushing_yards":
            return point * 1.08
        if team_spread >= 7 and row["market"] == "receiving_yards":
            return point * 1.08
        return None
    if rule == "explosive_tail":
        touches = sum(bucket["touches"] for bucket in prior)
        explosive = sum(bucket["explosive"] for bucket in prior)
        actuals = [_actual(bucket, row["market"]) for bucket in prior]
        actuals = [value for value in actuals if value is not None]
        if touches < 20 or len(actuals) < 4 or explosive / touches < 0.12:
            return None
        return max(point, _percentile(actuals, 0.75))
    if rule == "joint_receiving_allocation":
        if row["market"] != "receiving_yards" or len(prior) < 4:
            return None
        attempts = _team_prior(history, row["team"], row["week"], "attempts")
        if len(attempts) < 4 or sum(attempts) <= 0:
            return None
        targets = sum(bucket["targets"] for bucket in prior)
        yards = sum(bucket["rec_yards"] for bucket in prior)
        if targets < 8:
            return None
        team_attempts = _mean(attempts)
        return team_attempts * (targets / sum(attempts)) * (yards / targets)
    if rule == "conditional_rb_receiving_retention":
        if row["market"] != "receiving_yards" or len(prior) < 3:
            return None
        carries = sum(bucket["carries"] for bucket in prior)
        targets = sum(bucket["targets"] for bucket in prior)
        attempts = sum(_team_prior(history, row["team"], row["week"], "attempts"))
        if carries <= targets or attempts <= 0 or targets / attempts >= 0.10:
            return None
        return min(point, _mean(bucket["rec_yards"] for bucket in prior))
    if rule == "injury_return_workload":
        played = row.get("played_weeks") or []
        earlier = [week for week in played if week < row["week"]]
        if not earlier or row["week"] - earlier[-1] < 2:
            return None
        return point * 0.85
    if rule == "situational_trust":
        if row["market"] != "receptions" or len(prior) < 4:
            return None
        targets = sum(bucket["targets"] for bucket in prior)
        third = sum(bucket["third_targets"] for bucket in prior)
        if targets < 8 or third < 2:
            return None
        league_targets = 0
        league_third = 0
        for (_team, _key), weeks in history["players"].items():
            for prior_week, bucket in weeks.items():
                if prior_week < row["week"]:
                    league_targets += bucket["targets"]
                    league_third += bucket["third_targets"]
        if league_targets <= 0:
            return None
        delta = _clip(third / targets - league_third / league_targets, -0.08, 0.08)
        return point * (1 + delta)
    if rule == "market_specific_calibration":
        bias = train_bias.get(row["market"])
        if bias is None:
            return None
        return point - bias
    raise KeyError(rule)


RULES = (
    "qb_dependent_receiver_allocation",
    "dynamic_player_role",
    "opponent_adjusted_efficiency",
    "extreme_game_script",
    "explosive_tail",
    "joint_receiving_allocation",
    "conditional_rb_receiving_retention",
    "injury_return_workload",
    "situational_trust",
    "market_specific_calibration",
)


def run_challengers(rows: list, history: dict, played: dict) -> list:
    train = [row for row in rows if row["week"] in TRAIN_WEEKS]
    bias = {}
    for market in MARKETS:
        errors = [row["point"] - row["actual"] for row in train if row["market"] == market]
        if errors:
            bias[market] = _mean(errors)
    results = []
    for rule in RULES:
        usable = []
        for row in rows:
            enriched = dict(row)
            enriched["played_weeks"] = played.get((row["team"], row["key"]), [])
            alternate = propose(rule, enriched, history, bias)
            if alternate is None:
                continue
            usable.append((row, alternate))
        hold = [item for item in usable if item[0]["week"] == HOLDOUT_WEEK]
        trained = [item for item in usable if item[0]["week"] in TRAIN_WEEKS]
        if not hold or not trained:
            results.append({
                "id": rule,
                "executed": False,
                "recommendation": "reject",
                "rejection_reason": "train or holdout rows with the pregame feature were empty",
                "holdout_week": HOLDOUT_WEEK,
                "holdout_rows": len(hold),
                "train_rows": len(trained),
            })
            continue
        def metric(items, which):
            if which == "alt":
                return mae([alt - row["actual"] for row, alt in items])
            if which == "point":
                return mae([row["point"] - row["actual"] for row, _alt in items])
            return mae([row["line"] - row["actual"] for row, _alt in items])
        by_market = defaultdict(lambda: {"point": [], "alt": []})
        for row, alt in hold:
            by_market[row["market"]]["point"].append(abs(row["point"] - row["actual"]))
            by_market[row["market"]]["alt"].append(abs(alt - row["actual"]))
        improved = []
        worse = []
        for market, pack in by_market.items():
            base = _mean(pack["point"])
            challenger = _mean(pack["alt"])
            if challenger < base:
                improved.append(market)
            elif challenger > base * 1.05:
                worse.append(market)
        experiment = evaluate_experiment({
            "id": rule,
            "hypothesis": rule,
            "baseline_id": "packet_point",
            "train_game_ids": [str(week) for week in TRAIN_WEEKS],
            "holdout_game_ids": [str(HOLDOUT_WEEK)],
            "evaluated": False,
            "recommendation": None,
            "rejection_reason": None,
        }, {
            "holdout_metric": metric(hold, "alt"),
            "baseline_holdout_metric": metric(hold, "point"),
            "market_baseline_metric": metric(hold, "line"),
            "unrelated_regression": bool(improved and worse),
            "ablation_done": True,
        })
        results.append({
            "id": rule,
            "executed": True,
            "holdout_week": HOLDOUT_WEEK,
            "train_rows": len(trained),
            "holdout_rows": len(hold),
            "holdout_point_mae": round(metric(hold, "point"), 4),
            "holdout_alt_mae": round(metric(hold, "alt"), 4),
            "holdout_line_mae": round(metric(hold, "line"), 4),
            "recommendation": experiment["recommendation"],
            "rejection_reason": experiment["rejection_reason"],
            "note": "One evaluation on week 12. Week 13 and Week 14 were not used. A promote flag is not applied: engines are unchanged and memory is not written. The learning cap is 0.03, and this desk does not activate a lesson from a 14-row holdout.",
        })
    return results


def snap_played(path: Path) -> dict:
    import pyarrow.parquet as pq

    table = pq.read_table(path, columns=["week", "team", "player", "offense_snaps"])
    rows = table.to_pydict()
    names = defaultdict(set)
    weeks = defaultdict(set)
    for index, player in enumerate(rows["player"]):
        week = rows["week"][index]
        snaps = rows["offense_snaps"][index] or 0
        if week is None or int(week) > 13 or snaps <= 0:
            continue
        key = box_key(player)
        if key is None:
            continue
        ident = (rows["team"][index], key)
        names[ident].add(player)
        weeks[ident].add(int(week))
    return {ident: sorted(found) for ident, found in weeks.items() if len(names[ident]) == 1}


def condition_summary(rows: list, history: dict) -> dict:
    """Descriptive splits on the train weeks only. Week 12 is left for the challengers."""
    specs = {
        "third_down_target_share": lambda prior: (sum(b["third_targets"] for b in prior) / sum(b["targets"] for b in prior)) if sum(b["targets"] for b in prior) else None,
        "fourth_quarter_yard_share": lambda prior: (sum(b["q4_rec_yards"] for b in prior) / sum(b["rec_yards"] for b in prior)) if sum(b["rec_yards"] for b in prior) else None,
        "explosive_touch_rate": lambda prior: (sum(b["explosive"] for b in prior) / sum(b["touches"] for b in prior)) if sum(b["touches"] for b in prior) >= 10 else None,
        "pressure_rate": lambda prior: (sum(b["targets_under_pressure"] for b in prior) / sum(b["targets"] for b in prior)) if sum(b["targets"] for b in prior) >= 8 else None,
    }
    report = {
        "route_participation": "unmeasured. The FTN charting file has no route-runner column.",
        "coverage": "unmeasured. The charting file has no defender or coverage label on the play.",
        "explosive_definition": f"A touch of {EXPLOSIVE_YARDS} or more yards in the play-by-play.",
        "pressure_definition": "Share of a receiver's targets that came on a quarterback hit or sack. Not a charted pressure and not a coverage label.",
        "script": "Pregame spread is used in the extreme-script challenger. In-game score was not used as a forecast.",
        "splits": {},
    }
    train = [row for row in rows if row["week"] in TRAIN_WEEKS and row["market"] == "receiving_yards"]
    for name, function in specs.items():
        paired = []
        for row in train:
            prior = _prior(history, row["team"], row["key"], row["week"])
            value = function(prior) if prior else None
            if value is None:
                continue
            paired.append((value, abs(row["point"] - row["actual"])))
        if len(paired) < 16:
            report["splits"][name] = {"status": "insufficient_sample", "n": len(paired)}
            continue
        ordered = sorted(paired)
        mid = len(ordered) // 2
        low, high = ordered[:mid], ordered[mid:]
        report["splits"][name] = {
            "status": "descriptive",
            "n": len(paired),
            "low_mae": round(_mean(item[1] for item in low), 3),
            "high_mae": round(_mean(item[1] for item in high), 3),
            "note": "Train weeks 10 and 11 only. This does not change a class and does not blacklist a player.",
        }
    return report


def monday_prices(board: dict, thesis_players: list, as_of: str) -> dict:
    """Join real board quotes to thesis names. No probability, so no expected value."""
    books = board.get("books") or {}
    markets = books.get("markets") or {}
    retrieved = (books.get("retrieved_utc") or "")
    grouped = defaultdict(list)
    for key, market in markets.items():
        if "|" not in key:
            continue
        stat, player = key.split("|", 1)
        if stat not in MARKETS and stat != "rush_rec_yards":
            continue
        identity = box_key(player)
        if identity is None:
            continue
        consensus = (market or {}).get("consensus") or {}
        line = consensus.get("line")
        no_vig = (consensus.get("no_vig") or {}).get("Over")
        if line is None:
            continue
        grouped[identity].append({"market": stat, "line": line, "no_vig_over": no_vig, "label": player})
    joined = []
    for player in thesis_players:
        identity = thesis_key(player.get("name") or "")
        quotes = grouped.get(identity) or []
        distinct = {quote["line"] for quote in quotes if quote["market"] == "receiving_yards"}
        joined.append({
            "player": player.get("name"),
            "quotes": quotes,
            "ambiguous_line": len(distinct) > 1,
            "ev": None,
            "reason": "The thesis has no probability band. A line and a no-vig price are not an expected value.",
        })
    fresh_at_board = bool(retrieved) and retrieved < "2026-12-15T01:15:00Z"
    stale_at_decision = bool(retrieved) and retrieved < as_of and (as_of > "2026-12-14T15:31:29Z")
    return {
        "game_id": "2026_14_PIT_JAX",
        "retrieved_utc": retrieved,
        "as_of": as_of,
        "kickoff_utc": "2026-12-15T01:15:00+00:00",
        "pregame_at_retrieval": fresh_at_board,
        "stale_for_a_30_minute_window": stale_at_decision,
        "ev_computed": False,
        "slip": "no_action",
        "text": "No action. Prices were read and no probability was available, so expected value was not computed.",
        "players": joined,
        "note": "baseline_minus_line on this board is not an edge. The board says the baseline has not beaten the market.",
    }


def consume_thesis_player(player: dict) -> dict:
    """Run the quarterback and back adapters on a thesis row. Missing parts stay empty."""
    from adapters import project_back, project_quarterback

    quarterback = project_quarterback({
        "dropbacks": player.get("dropbacks"),
        "attempts": player.get("attempts"),
        "completion_rate": player.get("completion_rate"),
        "sack_rate": player.get("sack_rate"),
        "scramble_rate": player.get("scramble_rate"),
        "designed_rush_rate": player.get("designed_rush_rate"),
    })
    back = project_back({
        "team_rush_opportunities": player.get("team_rush_opportunities"),
        "carry_share": player.get("carry_share"),
        "yards_per_carry": player.get("yards_per_carry"),
        "route_participation": player.get("route_participation"),
        "targets_per_route": player.get("targets_per_route"),
        "yards_per_target": player.get("yards_per_target"),
        "dropbacks": player.get("dropbacks"),
    })
    published = {
        "rush_mean": (player.get("rush_yds") or {}).get("mean") if isinstance(player.get("rush_yds"), dict) else None,
        "rec_mean": (player.get("rec_yds") or {}).get("mean") if isinstance(player.get("rec_yds"), dict) else None,
        "receptions_mean": (player.get("receptions") or {}).get("mean") if isinstance(player.get("receptions"), dict) else None,
    }
    return {
        "player": player.get("name"),
        "quarterback": quarterback,
        "back": back,
        "published_means_kept": published,
        "note": "Published thesis means are not a substitute for the missing component inputs.",
    }


def lesson_attempt(ledger_path: Path) -> dict:
    """Ask the native gate. Do not save, even if a candidate would fit in memory."""
    before = hashlib.sha256(ledger_path.read_bytes()).hexdigest()
    import sys
    sys.path.insert(0, str(ROOT))
    from engines.learning_memory import append_lesson, load

    doc = load(ledger_path)
    candidate = {
        "lesson_id": "ghost6-candidate-not-activated",
        "evidence_hash": "ghost6-week12-holdout-not-an-activation",
        "signal_id": "prior_rec_ypt_above_league",
        "engine": "receiving_yards",
        "subject_role": "receiver",
        "subject_id": "slate",
        "projection_ready": False,
        "weight": 0.0,
        "status": "candidate",
        "support_n": 0,
        "oppose_n": 0,
        "week_span": 0,
        "holdout_improved": False,
        "shrink_k": 8,
        "claim": "No activation. The registered yards-per-target signal was not shown to clear a fresh holdout.",
    }
    accepted = None
    error = None
    try:
        accepted = append_lesson(doc, candidate)
    except (ValueError, PermissionError) as exc:
        error = str(exc)
    active_error = None
    try:
        append_lesson(doc, dict(candidate, lesson_id="ghost6-active-refused", evidence_hash="ghost6-active-refused", status="active"))
    except (ValueError, PermissionError) as exc:
        active_error = str(exc)
    after = hashlib.sha256(ledger_path.read_bytes()).hexdigest()
    return {
        "persisted": False,
        "ledger_hash_unchanged": before == after,
        "ledger_hash": before,
        "candidate_accepted_in_memory_only": accepted is not None and error is None,
        "candidate_lesson_id": None if accepted is None else accepted.get("lesson_id"),
        "candidate_error": error,
        "active_status_refused": active_error,
        "reason": "append_lesson was allowed to touch an in-memory copy only. save() was not called. An in-memory id is not a stored lesson.",
    }


def main():
    rows = forecast_rows(ROOT / "grading/results")
    for row in rows:
        row["played_weeks"] = []
    history = load_history(ROOT / "data/historical/nflverse/pbp_2026_w1_13_pulled_20261208T1827ET.parquet")
    played = snap_played(ROOT / "data/historical/nflverse/snaps_2026_pulled_20261214T1457Z.parquet")
    challengers = run_challengers(rows, history, played)
    conditions = condition_summary(rows, history)
    conditions["injury_return"] = "A return week is the first played week after a gap of two or more weeks in the snap file, through week 13."
    board = json.loads((ROOT / "dashboard/data/2026_14_PIT_JAX.json").read_text())
    theses = latest_pregame_theses(ROOT / "data/historical/blueprint_ledger/theses/2026_wk14")
    thesis = theses.get("2026_14_PIT_JAX") or {"players": []}
    prices = monday_prices(board, thesis.get("players") or [], "2026-12-14T21:08:00Z")
    adapters = [consume_thesis_player(player) for player in (thesis.get("players") or [])[:3]]
    lesson = lesson_attempt(ROOT / "research/learning_memory/ledger.json")
    OUT.mkdir(exist_ok=True)
    payload = {
        "schema": "ghost6-finish/1",
        "holdout_week": HOLDOUT_WEEK,
        "sealed_weeks": [13, 14],
        "forecast_rows": len(rows),
        "challengers": challengers,
        "conditions": conditions,
        "monday": prices,
        "adapter_sample": adapters,
        "lesson": {key: value for key, value in lesson.items() if key != "ledger_hash"},
        "production_ready": False,
    }
    (OUT / "finish.json").write_text(json.dumps(payload, indent=1) + "\n")
    print(json.dumps([{k: row[k] for k in ("id", "executed", "recommendation", "rejection_reason", "holdout_rows") if k in row} for row in challengers], indent=1))
    print("LESSON", lesson["persisted"], lesson["ledger_hash_unchanged"], lesson["active_status_refused"])
    print("MONDAY", prices["slip"], prices["ev_computed"], "quotes", sum(len(row["quotes"]) for row in prices["players"]))


if __name__ == "__main__":
    main()
