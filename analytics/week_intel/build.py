"""Build week intelligence for every scheduled game of a week.

    python -m analytics.week_intel.build --season 2026 --week 15 --out runs/week_intel_2026_wk15
        [--games 2026_15_BAL_PIT ...] [--spread-thresholds -3.5 2.5] [--total-thresholds 41.5 44.5]
        [--h1-spread-thresholds ...] [--h1-total-thresholds ...] [--as-of 2026-12-20T17:00Z] [--no-players]

Each game's ``as_of`` is its kickoff (or ``--as-of`` if earlier). Writes ``<game_id>.json`` per game,
``slate.json`` (index + checks) and flat CSVs. Contract: analytics/week_intel/output_contract.schema.json.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from analytics.week_intel import SCHEMA, data, quarters, team

STATUS = "RESEARCH_ONLY_NOT_BETTING_ADVICE"


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if isinstance(o, float) and np.isnan(o):
        return None
    raise TypeError(type(o))


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    if isinstance(o, float) and np.isnan(o):
        return None
    return o


def missing_sources() -> list[dict]:
    """Every source the mission asks for that this build does not have, and what stands in."""
    return [
        {"item": "sharp (Pinnacle/Circa) closing spreads and totals for past games", "status": "PARTIAL",
         "detail": "Historical ATS/OU use nflverse reported closes (book and time unverified). Pinnacle pre-kickoff quotes exist only for some 2026 wk6+ games in data/odds_history/clean (built 12-08).",
         "owner": "Codex sportsbook integration"},
        {"item": "first-half, second-half and quarter market lines (spreads, totals, moneylines)", "status": "MISSING",
         "detail": "No period odds for any season are stored. 1H lines here are derived (half the full-game close) or hypothetical thresholds, never prices.",
         "owner": "Codex sportsbook integration"},
        {"item": "alternate spread/total ladders for game lines", "status": "MISSING",
         "detail": "Only main lines stored; alt thresholds are applied to results as hypotheticals.", "owner": "Codex"},
        {"item": "official week 15 injury report / game-day inactives", "status": "PARTIAL",
         "detail": "Injury redistribution uses weekly roster status (nflverse roster_weekly pull) and games missed; the stored injuries file is from 12-05. Inactives post ~90 min before kickoff.",
         "owner": "Codex game-day refresh"},
        {"item": "route participation, routes run, TPRR (2026)", "status": "MISSING",
         "detail": "No free per-play 2026 route data (participation releases after the season). Snap share is the proxy.", "owner": "none (paid source)"},
        {"item": "measured pressure rate (2026)", "status": "MISSING",
         "detail": "Sacks and QB hits are reported as event counts and rates per dropback, never as pressure. FTN rusher counts give blitz rate (5+ rushers) directly.",
         "owner": "none (paid source)"},
        {"item": "coverage assignments, defensive alignment, shadow coverage", "status": "MISSING",
         "detail": "Not in any free source. Not fabricated; field-location vulnerability uses pass lane x depth from play-by-play.",
         "owner": "none (paid source)"},
        {"item": "coordinator and play-caller changes", "status": "PARTIAL",
         "detail": "Head coach per game from nflverse schedule; coordinator changes are not in a structured source.", "owner": "manual"},
        {"item": "nflverse player weekly stats 2026", "status": "STALE",
         "detail": "stats_player_week_2026.parquet stops at week 5; player production is rebuilt from play-by-play instead.", "owner": "data refresh"},
    ]


def build_game(row, args, tg_adj, tq, plays26, contexts) -> dict:
    as_of = row.kickoff_ts
    if args.as_of is not None:
        as_of = min(as_of, args.as_of)
    home, away = row.home_team, row.away_team
    spread_home = None if pd.isna(row.spread_line) else -float(row.spread_line)
    total = None if pd.isna(row.total_line) else float(row.total_line)
    pulled = contexts["games_pull"].get("pulled_utc")
    pulled_ts = pd.Timestamp(pulled) if pulled else None
    out = {
        "schema": SCHEMA, "status": STATUS,
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of_utc": as_of.isoformat(),
        "game": {"game_id": row.game_id, "season": int(row.season), "week": int(row.week), "home": home, "away": away,
                 "kickoff_utc": row.kickoff_ts.isoformat(), "roof": row.roof if isinstance(row.roof, str) else None,
                 "div_game": bool(row.div_game) if not pd.isna(row.div_game) else None,
                 "home_coach": row.home_coach, "away_coach": row.away_coach,
                 "final": bool(row.final)},
        "market_snapshot": {
            "line_kind": "pregame_snapshot" if pulled_ts is None or pulled_ts < row.kickoff_ts else "post_kickoff_snapshot",
            "source": data.LINE_SOURCE, "source_file": contexts["games_pull"].get("path"), "pulled_utc": pulled,
            "home_spread": spread_home, "away_spread": None if spread_home is None else -spread_home, "total": total,
            "caveat": data.LINE_CAVEAT + " Codex owns live book prices; use theirs for any price."},
        "teams": {},
    }
    for tm, is_home in ((home, True), (away, False)):
        ts = spread_home if is_home else (None if spread_home is None else -spread_home)
        sp, to = team.default_thresholds(ts, total)
        if args.spread_thresholds:
            sp = sorted(set(sp) | set(args.spread_thresholds))
        if args.total_thresholds:
            to = sorted(set(to) | set(args.total_thresholds))
        h1_sp = sorted({quarters.half_line(ts)} - {None} | set(args.h1_spread_thresholds or []))
        h1_to = sorted({quarters.half_line(total)} - {None} | set(args.h1_total_thresholds or []))
        blk = {"side": "home" if is_home else "away", "opponent": away if is_home else home,
               "current_team_spread": ts}
        blk["scoring"] = team.team_block(tm, int(row.season), as_of, tg_adj, sp, to)
        blk["quarters"] = quarters.quarter_block(tm, int(row.season), as_of, tq, h1_sp, h1_to)
        blk["quarters"]["first_half_threshold_inputs"] = {"spread": h1_sp, "total": h1_to}
        blk["coaching_by_score_state"] = {"season": quarters.coaching_block(tm, plays26, as_of),
                                          "last5": quarters.coaching_block(tm, plays26, as_of, last_n_games=5)}
        if contexts.get("players") is not None:
            from analytics.week_intel import players
            blk["players"] = players.player_block(tm, as_of, contexts["players"])
        if contexts.get("defense") is not None:
            from analytics.week_intel import defense
            opp = away if is_home else home
            blk["defense"] = defense.defense_block(tm, as_of, contexts["defense"])
            blk["offense_vs_comparable_defenses"] = defense.usage_vs_comparable(tm, opp, as_of, contexts["defense"])
        out["teams"][tm] = blk
    out["leakage"] = leakage_check(out, tg_adj, as_of)
    out["provenance"] = contexts["provenance"]
    out["missing_sources"] = contexts["missing"]
    return _clean(out)


def leakage_check(out: dict, tg: pd.DataFrame, as_of) -> dict:
    """Every game used in any window must have been final before as_of; the target game never appears."""
    used = set()
    for t in out["teams"].values():
        for w in t["scoring"]["windows"].values():
            used |= set(w.get("games", []))
        for w in t["quarters"]["windows"].values():
            used |= set(w.get("games", []))
    gid = out["game"]["game_id"]
    known = tg.drop_duplicates("game_id").set_index("game_id")["avail_ts"]
    late = sorted(g for g in used if g in known and known[g] > pd.Timestamp(as_of))
    return {"games_used": len(used), "target_game_used": gid in used, "games_final_after_as_of": late,
            "rule": "game usable only if kickoff + 4.5 h <= as_of",
            "pass": (gid not in used) and not late}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--games", nargs="*")
    ap.add_argument("--out", required=True)
    ap.add_argument("--as-of", type=lambda s: pd.Timestamp(s).tz_convert("UTC") if pd.Timestamp(s).tzinfo else pd.Timestamp(s, tz="UTC"))
    ap.add_argument("--spread-thresholds", type=float, nargs="*")
    ap.add_argument("--total-thresholds", type=float, nargs="*")
    ap.add_argument("--h1-spread-thresholds", type=float, nargs="*")
    ap.add_argument("--h1-total-thresholds", type=float, nargs="*")
    ap.add_argument("--no-players", action="store_true", help="skip P1 player/defense blocks")
    args = ap.parse_args(argv)

    g = data.games()
    sched = g[(g.season == args.season) & (g.week == args.week)]
    if args.games:
        sched = sched[sched.game_id.isin(args.games)]
    if sched.empty:
        print("no scheduled games", file=sys.stderr)
        return 2
    horizon = sched.kickoff_ts.max()
    tg = data.team_games(horizon, seasons=[args.season - 1, args.season])
    tg_adj = team.opponent_adjusted(tg)
    tq = quarters.team_quarters(tg_adj)
    plays26 = data.plays(args.season)
    games_pull = data.games_sources()[0]
    contexts = {"games_pull": games_pull, "missing": missing_sources(),
                "provenance": {"games": data.games_sources(),
                               "quarter_scores": [{"path": os.path.relpath(data.GAMEBOOK_Q, data.REPO), "role": "primary (official gamebook)"},
                                                  {"path": "nflverse play-by-play cumulative scores", "role": "fallback when no gamebook"}],
                               "plays": "analytics.pit_data.plays_season (nflverse pbp newest pull + pbp_log, FTN joined)"}}
    if not args.no_players:
        from analytics.week_intel import defense, players
        contexts["players"] = players.prepare(plays26, args.season)
        contexts["defense"] = defense.prepare(plays26, contexts["players"])
    os.makedirs(args.out, exist_ok=True)
    recall = run_recall(sched, args.out)
    index, blocked = [], []
    for row in sched.sort_values("kickoff_ts").itertuples():
        rec = recall.get(row.game_id)
        if rec is not None and rec["state"] == "BLOCKED":
            blocked.append({"game_id": row.game_id, "blockers": rec.get("blockers", [])})
            continue
        doc = build_game(row, args, tg_adj, tq, plays26, contexts)
        doc["recall"] = recall_summary(rec)
        path = os.path.join(args.out, f"{row.game_id}.json")
        with open(path, "w") as f:
            json.dump(doc, f, indent=1, default=_jsonable)
        index.append({"game_id": row.game_id, "kickoff_utc": doc["game"]["kickoff_utc"], "as_of_utc": doc["as_of_utc"],
                      "file": os.path.basename(path), "leakage_pass": doc["leakage"]["pass"], "final": doc["game"]["final"]})
    write_flat(args.out, index)
    write_summary(args.out, index)
    slate = {"schema": SCHEMA, "status": STATUS, "season": args.season, "week": args.week,
             "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "games": index, "blocked_by_recall": blocked, "quarter_score_crosscheck": data.quarter_crosscheck(),
             "player_vs_gamebook": players_reconcile(contexts),
             "missing_sources": contexts["missing"], "all_leakage_pass": all(i["leakage_pass"] for i in index)}
    with open(os.path.join(args.out, "slate.json"), "w") as f:
        json.dump(_clean(slate), f, indent=1, default=_jsonable)
    print(f"wrote {len(index)} games to {args.out}; leakage pass={slate['all_leakage_pass']}")
    if blocked:
        print(f"recall blocked {len(blocked)} game(s): {[b['game_id'] for b in blocked]}", file=sys.stderr)
    return 0 if slate["all_leakage_pass"] else 1


def run_recall(sched: pd.DataFrame, out_dir: str) -> dict:
    """Mandatory Ghost6 pregame recall for games not yet kicked off. Games already started are retro
    builds (data still cut at their kickoff) and carry no recall receipt."""
    now = pd.Timestamp.now(tz="UTC")
    pre = sched[sched.kickoff_ts > now].game_id.tolist()
    if not pre:
        return {}
    from ghost6.recall import guard
    receipts = guard("analytics.week_intel.build", pre, now.isoformat(), out_dir=out_dir)
    return {r["game_id"]: r for r in receipts}


def recall_summary(rec) -> dict:
    if rec is None:
        return {"state": "NOT_APPLICABLE_POSTKICKOFF",
                "note": "built after kickoff as a retro view; all data still cut at kickoff"}
    return {"state": rec["state"], "receipt_id": rec.get("receipt_id"), "as_of": rec.get("as_of"),
            "degraded": rec.get("degraded", []), "blockers": rec.get("blockers", []),
            "native_lessons": len(rec.get("native_lessons", [])),
            "external_lessons": [{"lesson_key": e.get("lesson_key"), "mandatory": e.get("mandatory"),
                                  "validation_status": e.get("validation_status"), "summary": e.get("mechanism") or e.get("summary")}
                                 for e in rec.get("external_lessons", [])],
            "weight_policy": "recall is context only; numeric weight 0 for every quarantined lesson"}


def players_reconcile(contexts) -> dict | None:
    if contexts.get("players") is None:
        return None
    from analytics.week_intel import players
    return players.reconcile_gamebook(contexts["players"]["player_games"])


def write_summary(out_dir: str, index: list[dict]) -> None:
    """SLATE.md: one readable table per game (season windows unless noted). Context, not picks."""
    L = ["# Week intel slate summary", "",
         "Research context only. ATS/OU use each past game's nflverse reported close. Q2 is the second quarter alone. "
         "None of these trends beat the closing line in held-out tests (see research/week_intel_2026-12-20/README.md).", ""]
    for i in index:
        doc = json.load(open(os.path.join(out_dir, i["file"])))
        ms = doc["market_snapshot"]
        L += [f"## {i['game_id']}  (kickoff {doc['game']['kickoff_utc'][:16]}Z, home line {ms['home_spread']}, total {ms['total']}, recall {doc['recall']['state']})", "",
              "| Team | L5 PF-PA | L10 PF-PA | Season ATS | Season O-U-P | L5 Q1 PF-PA | L5 Q2 PF-PA | Season Q2 W-L-T | Season HT W-L-T | L5 1H PF-PA | Season 2H adj |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for tm, b in doc["teams"].items():
            w5, w10, ws = (b["scoring"]["windows"][k] for k in ("last5", "last10", "season"))
            q5, qs = b["quarters"]["windows"]["last5"], b["quarters"]["windows"]["season"]
            if not ws.get("n") or not qs.get("n") or not q5.get("n"):
                L.append(f"| {tm} | insufficient history |  |  |  |  |  |  |  |  |  |")
                continue
            rec = lambda r: f"{r['w']}-{r['l']}-{r['p']}"
            L.append(f"| {tm} | {w5['points_for_pg']}-{w5['points_against_pg']} | {w10['points_for_pg']}-{w10['points_against_pg']} | "
                     f"{rec(ws['ats'])} | {ws['ou']['over']}-{ws['ou']['under']}-{ws['ou']['push']} | "
                     f"{q5['q1']['pf_pg']}-{q5['q1']['pa_pg']} | {q5['q2']['pf_pg']}-{q5['q2']['pa_pg']} | {rec(qs['q2']['won'])} | "
                     f"{rec(qs['first_half']['halftime'])} | {q5['first_half']['pf_pg']}-{q5['first_half']['pa_pg']} | "
                     f"{qs['second_half']['adjustment_pg']} |")
        L.append("")
    open(os.path.join(out_dir, "SLATE.md"), "w").write("\n".join(L) + "\n")


def write_flat(out_dir: str, index: list[dict]) -> None:
    """Flat CSVs (one row per game x team x window) for quick joins."""
    rows, qrows = [], []
    for i in index:
        doc = json.load(open(os.path.join(out_dir, i["file"])))
        for tm, b in doc["teams"].items():
            for wn, w in b["scoring"]["windows"].items():
                if not w.get("n"):
                    continue
                rows.append({"game_id": i["game_id"], "team": tm, "window": wn, "n": w["n"],
                             "pf_pg": w["points_for_pg"], "pa_pg": w["points_against_pg"], "total_pg": w["game_total_pg"],
                             "ats_w": w["ats"]["w"], "ats_l": w["ats"]["l"], "ats_p": w["ats"]["p"],
                             "over": w["ou"]["over"], "under": w["ou"]["under"], "ou_push": w["ou"]["push"],
                             "adj_off": w["opp_adjusted"]["off_pts_vs_opp_allowed_pg"],
                             "adj_def": w["opp_adjusted"]["def_pts_vs_opp_scored_pg"]})
            for wn, w in b["quarters"]["windows"].items():
                if not w.get("n"):
                    continue
                qrows.append({"game_id": i["game_id"], "team": tm, "window": wn, "n": w["n"],
                              "q1_pf": w["q1"]["pf_pg"], "q1_pa": w["q1"]["pa_pg"],
                              "q2_pf": w["q2"]["pf_pg"], "q2_pa": w["q2"]["pa_pg"], "q2_margin": w["q2"]["margin_pg"],
                              "q2_w": w["q2"]["won"]["w"], "q2_l": w["q2"]["won"]["l"], "q2_t": w["q2"]["won"]["p"],
                              "h1_pf": w["first_half"]["pf_pg"], "h1_pa": w["first_half"]["pa_pg"],
                              "h1_total": w["first_half"]["total_pg"],
                              "ht_w": w["first_half"]["halftime"]["w"], "ht_l": w["first_half"]["halftime"]["l"],
                              "ht_t": w["first_half"]["halftime"]["p"],
                              "h2_adjustment": w["second_half"]["adjustment_pg"]})
    pd.DataFrame(rows).to_csv(os.path.join(out_dir, "team_windows.csv"), index=False)
    pd.DataFrame(qrows).to_csv(os.path.join(out_dir, "quarter_windows.csv"), index=False)


if __name__ == "__main__":
    sys.exit(main())
