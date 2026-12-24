"""Bind graded prices and selections to verified pre-kickoff packet evidence.

A recorded result with numeric odds and a pregame-looking timestamp is not
sufficient. The game needs an elected, scored pre-kickoff LOCK. The quote must
come from an approved book (FanDuel, DraftKings, Pinnacle, BetMGM) and be
verified as pulled strictly before kickoff.

Packet binding (updated 2026-12-21, refs NFL-49, approved by Rico): a quote is
exact when it reproduces from the LOCK's bound packet, OR from the immutable
git packet the grading row cites, provided that packet's own book pull and
generation timestamps are strictly before kickoff and it was committed before kickoff. A quote is no longer
rejected only because it was pulled after the LOCK's exact second. Quotes at or
after kickoff, unapproved books, results that do not reproduce from the saved
official ESPN final, and quotes without pre-kickoff proof stay excluded.
These rows grade the packet's baseline side, not SIM V7. They are reference only and
earn no readiness credit; SIM V7 is graded by evaluation.frozen_simv7.
This module never writes or synthesizes historical inputs.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess

# Approved books only (Rico). Keys are the lowercase ids used in grading rows.
APPROVED_BOOKS = {"fanduel": "FanDuel", "draftkings": "DraftKings",
                 "pinnacle": "Pinnacle", "betmgm": "BetMGM"}


def _utc(s):
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return d if d.tzinfo is not None else None
    except (AttributeError, TypeError, ValueError):
        return None


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _git_packet(root, ref, path):
    kwargs = dict(stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                  env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, check=False)
    timestamp = subprocess.run(["git", "-C", str(root), "show", "-s", "--format=%cI", ref], **kwargs)
    stamp = _utc(timestamp.stdout.decode("ascii").strip()) if not timestamp.returncode else None
    if stamp is None:
        return None, None
    result = subprocess.run(["git", "-C", str(root), "show", f"{ref}:{path}"], **kwargs)
    return (result.stdout, stamp) if result.returncode == 0 else (None, None)


def _packet(root, lock, row, cache):
    inputs = lock.get("inputs") or {}
    wanted = inputs.get("packet_sha256")
    path = f"pregame/packets/{lock['game_id']}/packet.json"
    source = (row.get("packet") or {}).get("source")
    match = re.fullmatch(r"git:([a-f0-9]{40}):" + re.escape(path), source or "")
    original = lock.get("code_commit")
    if not isinstance(wanted, str) or not re.fullmatch("[a-f0-9]{64}", wanted):
        return None
    refs = dict.fromkeys(x for x in (match[1] if match else None, original)
                         if isinstance(x, str) and re.fullmatch("[a-f0-9]{40}", x))
    locked_at = _utc(lock.get("locked_utc"))
    for ref in refs:
        key = wanted, ref, path, lock.get("locked_utc")
        if key not in cache:
            # The grader often cites a bulk refresh. It may still be
            # reproduced against the earlier immutable lock-time tree,
            # but never by relabeling a mutable working-tree packet.
            raw, commit_utc = _git_packet(root, ref, path)
            try:
                packet = json.loads(raw) if raw and _digest(raw) == wanted else None
            except (UnicodeError, ValueError):
                packet = None
            if (isinstance(packet, dict) and (packet.get("game") or {}).get("game_id") == lock["game_id"]
                    and locked_at and commit_utc and commit_utc <= locked_at):
                cache[key] = packet, ref, wanted
            else:
                cache[key] = None
        if cache[key] is not None:
            return cache[key]
    return None


def _match_market(packet, row):
    books = packet.get("books") or {}
    market, side, book = (row.get(k) for k in ("market_type", "side", "book"))
    line, price = [(row.get(k) or {}).get("value") for k in ("bet_line", "bet_price")]
    if not isinstance(book, str) or book in {"consensus", "open", "unknown"}:
        return False
    if row["kind"] == "flagged_prop":
        if not _num(line):
            return False
        matches = [q for q in ((books.get("prop_check") or {}).get("rows") or [])
                   if (q.get("player"), q.get("stat"), q.get("book"), q.get("line"))
                   == (row.get("player"), market, book, line) and q.get("reference_only") is not True]
        if len(matches) != 1:
            return False
        q = matches[0]
        d = q.get("baseline_minus_line")
        return (_num(d) and d != 0 and side == ("Over" if d > 0 else "Under")
                and (q.get("prices") or {}).get(side) == price)
    if market not in ("moneyline", "spread", "total"):
        return False
    samplers = (packet.get("team_projection") or {}).get("samplers") or {}
    prefix, sep, name = str(row.get("market_key", "")).partition("|")
    sample = samplers.get(name) if sep and prefix == market else None
    if not isinstance(sample, dict):
        return False
    home, away = [(packet.get("game") or {}).get(k) for k in ("home", "away")]
    model_market = "home_spread" if market == "spread" else "total"
    model_line = None if market == "moneyline" else (packet.get("market") or {}).get(model_market)
    if market == "moneyline":
        p = sample.get("home_win")
        v = sample.get("away_win", 1-p if _num(p) else None)
        chosen = (home if p >= v else away) if _num(p) and _num(v) else None
        if line is not None and line != "unknown":
            return False
    elif market == "spread":
        p = sample.get("home_covers_market_spread")
        chosen = (home if p >= 0.5 else away) if _num(p) else None
    else:
        p = sample.get("over_market_total")
        chosen = ("Over" if p >= 0.5 else "Under") if _num(p) else None
    q = ((books.get("markets") or {}).get(market, {}).get("books") or {}).get(book)
    return (bool(chosen) and chosen == side and isinstance(q, dict) and q.get("reference_only") is not True
            and (q.get("prices") or {}).get(side) == price
            and (market == "moneyline" or (_num(line) and line == q.get("line") == model_line)))


def _final_box(root, game_id, event, expected_scores, when, cache):
    key = game_id, str(event), expected_scores, when
    if key in cache:
        return cache[key]
    cache[key] = None
    fn = f"espn_summary_{game_id}_{event}.json"
    base = root / "grading" / "results" / "sources"
    from grading.espn import ESPNActuals
    for path in (base / "market_evidence_final" / fn, base / fn):
        if not path.is_file():
            continue
        try:
            raw = path.read_bytes()
            saved = json.loads(raw)
            manifest = path.parent / "RECOVERY_MANIFEST.json"
            if path.parent.name == "market_evidence_final":
                m = json.loads(manifest.read_bytes())
                recorded = [x for x in m.get("events", []) if x.get("file") == path.name]
                if (m.get("schema") != "nfl-market-final-actuals-recovery/1" or len(recorded) != 1
                        or recorded[0].get("sha256_saved_header_boxscore") != _digest(raw)
                        or recorded[0].get("sha256_full_response") != saved.get("sha256_full_response")):
                    continue
            obtained = _utc(saved.get("retrieved_utc"))
            if (saved.get("game_id") != game_id or str(saved.get("event")) != str(event)
                    or saved.get("url") != f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={event}"
                    or not re.fullmatch("[a-f0-9]{64}", str(saved.get("sha256_full_response")))
                    or not obtained or not when or obtained <= when):
                continue
            actuals = ESPNActuals(game_id, saved, str(path.relative_to(root)))
            if actuals.final() and (actuals.score(actuals.home), actuals.score(actuals.away)) == expected_scores:
                _, _, away, home = game_id.split("_")
                if (actuals.home, actuals.away) == (home, away):
                    cache[key] = actuals
                    return actuals
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def _verified_result(root, score, row, cache):
    final = score.get("final") or {}
    home_score, away_score = [final.get(k) for k in ("home_score", "away_score")]
    if final.get("status") != "STATUS_FINAL" or not all(type(n) is int and n >= 0 for n in (home_score, away_score)):
        return None
    _, _, away, home = row["game_id"].split("_")
    market, selection = row.get("market_type"), row.get("side")
    line = (row.get("bet_line") or {}).get("value")
    if row["kind"] == "flagged_prop":
        # The official final player archive must identify the athlete and
        # replay the exact stat; DNP/unresolved aliases are never zero filled.
        game_id, event = row["game_id"], final.get("espn_event")
        if not re.fullmatch("[0-9]+", str(event)):
            return None
        actuals = _final_box(root, game_id, event, (home_score, away_score),
                             _utc(final.get("kickoff_espn_utc")), cache)
        if actuals is None:
            return None
        try:
            who = actuals.resolve_full(row.get("player"), row.get("team"))
            observed = actuals.stat(who.get("gsis_id"), row.get("player"), row.get("team"), market)
            if not _num(observed) or observed != (row.get("actual") or {}).get("value"):
                return None
            value = (observed - line) * (1 if selection == "Over" else -1)
        except (KeyError, TypeError, ValueError, OSError):
            return None
    elif market == "total":
        value = (home_score + away_score - line) * (1 if selection == "Over" else -1)
    elif market in ("moneyline", "spread") and selection in (home, away):
        # Packet spread line is recorded for the home team, not the side.
        margin = home_score - away_score + (line if market == "spread" else 0)
        value = margin * (1 if selection == home else -1)
    else:
        return None
    return "win" if value > 0 else "loss" if value < 0 else "push"


def _cited_packet(root, lock, row, kick, cache):
    """Immutable git packet cited by the grading row (pre-kickoff quote refresh).

    Returns (packet, ref, sha256, committed_before_kickoff) or None. Bytes must be
    readable from the cited commit and belong to this game; the caller checks the
    quote timing against the packet's own pull and generation timestamps.
    """
    path = f"pregame/packets/{lock['game_id']}/packet.json"
    source = (row.get("packet") or {}).get("source")
    match = re.fullmatch(r"git:([a-f0-9]{40}):" + re.escape(path), source or "")
    if not match or kick is None:
        return None
    ref = match[1]
    key = "cited", ref, path
    if key not in cache:
        raw, commit_utc = _git_packet(root, ref, path)
        try:
            packet = json.loads(raw) if raw else None
        except (UnicodeError, ValueError):
            packet = None
        if isinstance(packet, dict) and (packet.get("game") or {}).get("game_id") == lock["game_id"]:
            cache[key] = packet, ref, _digest(raw), bool(commit_utc and commit_utc < kick)
        else:
            cache[key] = None
    return cache[key]


def collect(root: Path, results_dir: Path, elected, holdout_first_week, break_even):
    """Collect a unique exact bet observation, never both copies of repeated sampler output."""
    cache, box_cache, locked, eligible = {}, {}, {}, {}
    exclusions = Counter()
    for entry in elected:
        if entry.get("status") != "SCORED" or entry.get("market_comparison") == "NOLINE":
            continue
        loc = root / entry["lock"]
        lock, score = [json.loads((loc / fn).read_bytes()) for fn in ("LOCK.json", "SCORE.json")]
        final = score.get("final") or {}
        kicks = [t for t in (_utc(final.get("kickoff_espn_utc")), _utc(lock.get("kickoff_utc"))) if t]
        kick_final = min(kicks) if kicks else None
        lock_time = _utc(lock.get("locked_utc"))
        # Older SCORE.json files (Week 10) carry no kickoff_espn_utc; the LOCK's own
        # kickoff_utc then proves the lock and the scoring order.
        if (score.get("game_id") == lock.get("game_id") == entry.get("game_id")
                and _utc(score.get("locked_utc")) == lock_time and lock_time
                and _utc(score.get("scored_utc")) and kick_final
                and lock_time < kick_final and _utc(score.get("scored_utc")) > kick_final):
            locked[lock["game_id"]] = lock, score
    for path in sorted(results_dir.glob("*.jsonl")):
        if path.name.endswith(".research.jsonl"):
            continue
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("kind") not in ("flagged_prop", "team_market"):
                continue
            if row.get("result") not in ("win", "loss"):
                exclusions["push_or_unknown"] += 1
                continue
            price = (row.get("bet_price") or {}).get("value")
            if not _num(price) or abs(price) < 100:
                exclusions["no_real_price"] += 1
                continue
            gid = row.get("game_id")
            match = re.fullmatch(r"2026_(\d{2})_[A-Z]{2,3}_[A-Z]{2,3}", gid or "")
            if not match or path.stem != gid or int(match[1]) < holdout_first_week:
                exclusions["seen_or_invalid_game"] += 1
                continue
            if gid not in locked:
                exclusions["no_elected_scored_priced_lock"] += 1
                continue
            if str(row.get("book") or "").strip().lower() not in APPROVED_BOOKS:
                exclusions["unapproved_book"] += 1
                continue
            lock, score = locked[gid]
            seen = [_utc((row.get(k) or {}).get("pulled_utc")) for k in ("bet_price", "bet_line")]
            kicks = [t for t in (_utc((score.get("final") or {}).get("kickoff_espn_utc")),
                                 _utc(lock.get("kickoff_utc"))) if t]
            lock_time = _utc(lock.get("locked_utc"))
            if not all((*seen, lock_time)) or not kicks:
                exclusions["unverified_pregame_timing"] += 1
                continue
            kick = min(kicks)
            # Verified pull strictly before kickoff. Pulling after the LOCK second is allowed.
            if not (max(seen) < kick and lock_time < kick):
                exclusions["quote_at_or_after_kickoff"] += 1
                continue
            packet = origin_ref = origin_hash = None
            binding = None
            bound = _packet(root, lock, row, cache)
            if bound is not None:
                p, ref, h = bound
                source_time = _utc((p.get("books") or {}).get("retrieved_utc"))
                generated = _utc(p.get("generated_utc"))
                if (source_time and generated and seen[0] == seen[1] == source_time <= generated <= lock_time
                        and _match_market(p, row)):
                    packet, origin_ref, origin_hash, binding = p, ref, h, "lock_packet"
            if packet is None:
                cited = _cited_packet(root, lock, row, kick, cache)
                if cited is None:
                    exclusions["packet_not_bound_to_elected_lock" if bound is None
                               else "market_selection_or_price_mismatch"] += 1
                    continue
                p, ref, h, committed_pre = cited
                source_time = _utc((p.get("books") or {}).get("retrieved_utc"))
                generated = _utc(p.get("generated_utc"))
                if not source_time or not generated or not (seen[0] == seen[1] == source_time <= generated < kick):
                    exclusions["unverified_pregame_timing"] += 1
                    continue
                if not _match_market(p, row):
                    exclusions["market_selection_or_price_mismatch"] += 1
                    continue
                if not committed_pre:      # its own timestamps are then the only proof, and anyone can write those
                    exclusions["cited_packet_committed_after_kickoff"] += 1
                    continue
                packet, origin_ref, origin_hash = p, ref, h
                binding = "cited_packet_committed_before_kickoff"
            if _verified_result(root, score, row, box_cache) != row["result"]:
                exclusions["result_not_reproduced_from_final"] += 1
                continue
            kind = "prop:" if row["kind"] == "flagged_prop" else "team:"
            market, side, book = [row[k] for k in ("market_type", "side", "book")]
            key = gid, kind+market, row.get("player"), side, book, (row.get("bet_line") or {}).get("value"), price
            if key in eligible:
                exclusions["duplicate_exact_wager"] += 1
                continue
            eligible[key] = {"game_id": gid, "week": int(match[1]), "market": kind+market,
                             "win": row["result"] == "win", "price": price, "break_even": break_even(price),
                             "book": book, "file": f"grading/results/{path.name}",
                             "packet_git_ref": origin_ref, "packet_sha256": origin_hash,
                             "binding": binding,
                             "quote_after_lock": max(seen) > lock_time}
    return list(eligible.values()), dict(exclusions)
