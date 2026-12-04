"""Build a separate, opt-in Breakout Radar next to the unchanged Legacy MC board."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import re

from engines.breakout_radar import evaluate_player, THRESHOLDS
from engines.exact_market import count_at
from sunday.kickoff import nfl_official_kickoff

SHA = re.compile(r"[0-9a-f]{64}\Z")
GAME = re.compile(r"[0-9]{4}_[0-9]{2}_[A-Z]+_[A-Z]+\Z")
HISTORY_SIGNAL_KEYS = ("routes_recent", "routes_previous", "route_dropbacks_recent",
                       "route_dropbacks_previous", "personnel_recent_active")


def stamp(x):
    if not isinstance(x, str):
        raise ValueError("timestamp must be a string with timezone")
    t = datetime.fromisoformat(x.replace("Z", "+00:00"))
    if t.utcoffset() is None:
        raise ValueError("timestamp must include timezone")
    return t


def pinned(path, expected, limit=16 * 1024 * 1024):
    if not isinstance(expected, str) or not SHA.fullmatch(expected):
        raise ValueError("input requires an exact SHA-256 pin")
    with Path(path).open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("input size or SHA-256 mismatch")
    return json.loads(data)


def _ref(local, item, cutoff, *, max_age=None):
    when = stamp(item["available_utc"])
    if when > cutoff or (max_age is not None and cutoff - when > max_age):
        raise ValueError("evidence is future-dated or stale")
    relative = Path(item["path"])
    path = (local / relative).resolve()
    if relative.is_absolute() or not path.is_relative_to(local):
        raise ValueError("evidence path escapes the supplied bundle")
    return pinned(path, item["sha256"])


def legacy_probabilities(doc, game_id, teams):
    meta = doc["meta"]
    game = meta["game"]
    if (game["game_id"] != game_id or {game["home"], game["away"]} != teams
            or not str(meta["engine"]).startswith("sim_v7.")
            or meta.get("experimental_target_budget") or game.get("research_target_budget")
            or game.get("breakout_proxy_plans") or game.get("personnel_scenario")):
        raise ValueError("not the unmodified same-game Legacy MC forecast")
    out = {}
    for row in doc.get("unconditional_records", ()):
        if (row.get("market"), row.get("method"), row.get("scenario"), row.get("execution_status")) != (
                "rec_yds", "mc", "unconditional", "OK"):
            continue
        key = (row.get("team"), row.get("player_id"))
        if (row.get("game_id") != game_id or key[0] not in teams or not key[1] or key in out):
            raise ValueError("Legacy MC series has mismatched or duplicate identity")
        values = {}
        for t in row.get("audit_threshold_probabilities") or ():
            k = str(t.get("threshold")) + "+"
            if t.get("event") == "stat_gte_threshold" and k in THRESHOLDS:
                values[k] = t["probability"]
        if row.get("exact_market_counts"):
            for k in THRESHOLDS:
                if k not in values:
                    c = count_at(row["exact_market_counts"], int(k[:-1]))
                    values[k] = (c["over"] + c["push"]) / c["n"]
        out[key] = values
    return out


def legacy_target_means(doc, game_id, teams):
    """Optional depth evidence from original Legacy MC; no synthesized low volume."""
    from engines.breakout_radar import number
    out = {}
    for r in doc.get("unconditional_records", ()):
        if (r.get("market"), r.get("method"), r.get("scenario"), r.get("execution_status")) != (
                "targets", "mc", "unconditional", "OK"):
            continue
        key = (r.get("team"), r.get("player_id"))
        if r.get("game_id") != game_id or key[0] not in teams or not key[1] or key in out:
            raise ValueError("Legacy MC target series has mismatched or duplicate identity")
        out[key] = number((r.get("distribution") or {}).get("mean"),0)
    return out


def market_status(market, pid, game_id, cutoff):
    if not market:
        return "unknown"
    if (market.get("game_id") != game_id or market.get("book") != "draftkings"
            or market.get("market") != "player_reception_yds"
            or market.get("period") != "FULL_GAME"):
        raise ValueError("unbound or wrong-market DraftKings receipt")
    at = stamp(market["observed_utc"])
    if not timedelta(0) <= cutoff - at <= timedelta(hours=6):
        return "unknown"
    matches = [p for p in market.get("quotes", ()) if p.get("player_id") == pid]
    from engines.breakout_radar import number
    if any(number(q.get("line"), 0) is not None and
           all(number(q.get(k)) is not None and abs(q[k]) >= 100 for k in ("over", "under"))
           for q in matches):
        return "active"
    return "verified_no_line" if not matches and market.get("complete_player_market") is True else "unknown"


def build(repo, *, game_id, bundle, bundle_sha256, board, board_sha256, policy_now=None):
    """Pre-kickoff only. Schedules, census and forecast hash do not fall back to inference."""
    from dashboard.brief import _breakout_sidecar

    if not GAME.fullmatch(game_id):
        raise ValueError("invalid game ID")
    packet_path = repo / "pregame" / "packets" / game_id / "packet.json"
    packet = json.loads(packet_path.read_bytes())
    teams = {packet["game"][x] for x in ("home", "away")}
    # Validate the verified complete personnel census and same immutable packet.
    baseline_board = _breakout_sidecar(game_id, board, board_sha256, teams, repo=repo)
    if not baseline_board["census"]:
        raise ValueError("no verified both-team breakout census")
    doc = pinned(bundle, bundle_sha256)
    if (doc.get("schema") != "nfl-breakout-radar-input/1" or doc.get("game_id") != game_id
            or doc.get("packet_sha256") != baseline_board["packet_sha256"]):
        raise ValueError("radar bundle must match the verified game packet")
    if stamp(baseline_board["as_of_utc"]) > (cutoff := stamp(doc["as_of_utc"])):
        raise ValueError("census is newer than the radar cutoff")
    if baseline_board["personnel_fingerprint"] != doc.get("personnel_fingerprint") or not doc.get("personnel_fingerprint"):
        raise ValueError("radar bundle must match the same verified personnel snapshot")
    clock = policy_now or datetime.now(timezone.utc)
    schedule = nfl_official_kickoff(repo, game_id)
    if (schedule["status"] != "OK" or not schedule["kickoff_utc"]
            or not cutoff <= clock < schedule["kickoff_utc"]
            or any(stamp(schedule[k]) > cutoff for k in ("retrieved_utc", "as_of"))):
        raise ValueError("no current pregame eligibility with verified official kickoff")
    root = Path(bundle).resolve().parent
    legacy_artifact = _ref(root, doc["legacy"], cutoff)
    legacy = legacy_probabilities(legacy_artifact, game_id, teams)
    target_means = legacy_target_means(legacy_artifact, game_id, teams)
    for q in legacy_artifact["meta"]["game"].get("qb_resolution", {}).values():
        if q.get("as_of") and stamp(q["as_of"]) > cutoff:
            raise ValueError("Legacy MC source is newer than the radar cutoff")
    evidence = _ref(root, doc["evidence"], cutoff)
    if evidence.get("game_id") != game_id or stamp(evidence["as_of_utc"]) > cutoff:
        raise ValueError("historical evidence must match the game and cutoff")
    market = _ref(root, doc["market"], cutoff) if doc.get("market") else None
    out = []
    by_player = evidence.get("player_history") or {}
    opp_reports = evidence.get("opponent_reports") or {}
    for c in baseline_board["census"]:
        team, pid = c["team"], c["player_id"]
        if c["position"] not in {"WR", "TE", "RB", "FB"}:
            continue
        key = team, pid
        hist = dict(by_player.get(team, {}).get(pid, {}))
        # Aggregate source observations do not prove route participation.
        if hist.get("route_basis") != "observed_receiver_routes_per_dropback":
            for k in HISTORY_SIGNAL_KEYS[:-1]:
                hist.pop(k, None)
        if hist.get("personnel_basis") != "observed_on_field_charted_11_12_13":
            hist.pop("personnel_recent_active", None)
        opp = next(iter(teams - {team}))
        info = opp_reports.get(opp)
        if info and (info.get("defense") != opp or stamp(info["as_of_utc"]) > cutoff or
                     info.get("projection_ready") is not False):
            raise ValueError("opponent evidence does not match this game or cutoff")
        from engines.breakout_radar import number
        available_volume = [v for v in (target_means.get(key), number(hist.get("prior_targets"),0)) if v is not None]
        price = market_status(market, pid, game_id, cutoff)
        radar = evaluate_player(prior_targets=min(available_volume,default=None),
                                price_status=price,
                                history=hist, defense=info, legacy=legacy.get(key),
                                availability=c["availability"])
        out.append({k: c[k] for k in ("team", "player", "player_id", "position", "availability")} | radar |
                   {"price_status":price, "legacy_projected_targets":target_means.get(key),
                    "historical_prior_targets":hist.get("prior_targets")})
    return {"schema":"nfl-breakout-radar/1", "game_id":game_id, "as_of_utc":doc["as_of_utc"],
            "official_kickoff_utc":schedule["kickoff_utc"].isoformat(), "packet_sha256":baseline_board["packet_sha256"],
            "research_only": True, "projection_ready": False, "forecast_changed":False,
            "legacy_sha256":doc["legacy"]["sha256"], "evidence_sha256":doc["evidence"]["sha256"],
            "breakout_board_sha256":board_sha256, "opponent_reports":opp_reports, "rows":out}


def markdown(doc):
    def safe(s):
        from dashboard.brief import _md_cell
        return _md_cell(str(s))
    def fmt(p):
        return "—" if p is None else f"{p:.1%}"
    rows = sorted(doc["rows"], key=lambda r: (not r["flag"], r["team"], r["player"]))
    out = ["## Breakout Radar (research only)",
           "Flags do not change Legacy MC probabilities or rankings. Missing probabilities are not zero."]
    for team, report in sorted(doc.get("opponent_reports", {}).items()):
        roles = ", ".join(report.get("trigger_roles") or ()) or "none"
        hit_or_sack = (report.get("pressure_proxy") or {}).get("rate")
        out.append(f"- {safe(team)}: primary suppression signals: {safe(roles)}; hit-or-sack proxy: {fmt(hit_or_sack)}.")
    out += ["", "| Player | Cohort | DK evidence | Legacy 60+ | Legacy 80+ | Legacy 100+ | Radar |",
            "|---|---|---|---:|---:|---:|---|"]
    for row in rows:
        out.append("| " + " | ".join([safe(row["player"]), safe(row["cohort"]), safe(row.get("price_status","unknown")),
                    *(fmt(row["legacy_mc"][t]) for t in THRESHOLDS),
                    safe(", ".join(row["reasons"]) or ("unavailable" if row["availability"] != "available" else "—"))]) + " |")
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", required=True)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--bundle-sha256", required=True)
    p.add_argument("--breakout-board", type=Path, required=True)
    p.add_argument("--breakout-board-sha256", required=True)
    p.add_argument("--out", type=Path, required=True, help="new directory; never overwrite forecast artifacts")
    a = p.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    try:
        doc = build(repo, game_id=a.game, bundle=a.bundle, bundle_sha256=a.bundle_sha256,
                    board=a.breakout_board, board_sha256=a.breakout_board_sha256)
        a.out.mkdir(parents=True, exist_ok=False)
        (a.out / "breakout-radar.json").write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
        (a.out / "BREAKOUT-RADAR.md").write_text(markdown(doc))
    except (OSError, ValueError, TypeError, KeyError) as e:
        p.error(str(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
