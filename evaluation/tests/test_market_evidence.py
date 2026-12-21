"""Exact lock-time market evidence and game-clustered readiness regressions."""
from hashlib import sha256
import json
import os
import subprocess

from evaluation import market_evidence as M
from evaluation import readiness as R

GAME = "2026_13_KC_LA"
PRICE = "2026-12-03T20:00:00Z"
GENERATED = "2026-12-03T20:01:00Z"
LOCKED = "2026-12-03T22:00:00Z"
KICKOFF = "2026-12-04T01:15:00Z"
FINAL = "2026-12-04T05:00:00Z"


def _dump(path, d):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, sort_keys=True)+"\n")
    return sha256(path.read_bytes()).hexdigest()


def _git(root, *args, date=GENERATED):
    env = {**os.environ, "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.test",
           "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.test",
           "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    return subprocess.check_output(["git", "-C", str(root), *args], env=env, text=True).strip()


def _inputs(root):
    _git(root, "init", "-q")
    packet_rel = f"pregame/packets/{GAME}/packet.json"
    p = {"generated_utc": GENERATED, "game": {"game_id": GAME, "home": "LA", "away": "KC"},
         "market": {"home_spread": -3.5},
         "team_projection": {"samplers": {"one": {"home_covers_market_spread": 0.62},
                                             "two": {"home_covers_market_spread": 0.61}}},
         "books": {"retrieved_utc": PRICE, "markets": {
             "spread": {"books": {"fanduel": {"line": -3.5, "prices": {"LA": -110, "KC": -110}}}}}}}
    h = _dump(root/packet_rel, p)
    _git(root, "add", packet_rel)
    _git(root, "commit", "-qm", "Original pregame packet")
    orig = _git(root, "rev-parse", "HEAD")
    _git(root, "commit", "--allow-empty", "-qm", "Later bulk refresh", date=FINAL)
    later = _git(root, "rev-parse", "HEAD")
    selected = f"snapshots/{GAME}/20261203T220000Z"
    score = {"game_id": GAME, "locked_utc": LOCKED, "scored_utc": FINAL, "final": {
        "status": "STATUS_FINAL", "kickoff_espn_utc": KICKOFF, "home_score": 25, "away_score": 21}}
    lock = {"game_id": GAME, "kickoff_utc": KICKOFF, "locked_utc": LOCKED, "code_commit": orig,
            "inputs": {"packet_sha256": h}}
    _dump(root/selected/"LOCK.json", lock)
    _dump(root/selected/"SCORE.json", score)
    results = root/"grading/results"
    results.mkdir(parents=True)
    row = {"kind": "team_market", "result": "win", "market_type": "spread", "market_key": "spread|one",
           "side": "LA", "book": "fanduel", "game_id": GAME, "packet": {"source": f"git:{later}:{packet_rel}"},
           "bet_price": {"value": -110, "pulled_utc": PRICE}, "bet_line": {"value": -3.5, "pulled_utc": PRICE}}
    elected = [{"status": "SCORED", "game_id": GAME, "lock": selected, "market_comparison": "SCORED_VS_FROZEN_QUOTES"}]
    return results, row, elected, orig, later


def _collect(root, results, rows, elected):
    (results/f"{GAME}.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
    return M.collect(root, results, elected, R.HOLDOUT_FIRST_WEEK, R.break_even)


def test_recover_earlier_bound_packet_not_later_pointer_and_deduplicate(tmp_path):
    res, row, elected, orig, _ = _inputs(tmp_path)
    exact, excluded = _collect(tmp_path, res, [row, dict(row, market_key="spread|two")], elected)
    assert len(exact) == 1 and exact[0]["packet_git_ref"] == orig
    assert exact[0]["break_even"] == R.break_even(-110)
    assert excluded == {"duplicate_exact_wager": 1}


def test_no_wrong_quote_late_source_wrong_line_or_incorrect_result(tmp_path):
    res, row, elected, _, later = _inputs(tmp_path)
    invalid = [dict(row, bet_price=dict(row["bet_price"], value=-109)),
               dict(row, bet_line=dict(row["bet_line"], pulled_utc="2026-12-03T22:00:01Z")),
               dict(row, bet_line=dict(row["bet_line"], value=-4.5)),
               dict(row, result="loss")]
    exact, excluded = _collect(tmp_path, res, invalid, elected)
    assert not exact and excluded == {"market_selection_or_price_mismatch": 2,
                                       "unverified_pregame_timing": 1, "result_not_reproduced_from_final": 1}
    loc = tmp_path/elected[0]["lock"]/"LOCK.json"
    lock = json.loads(loc.read_bytes()); lock["code_commit"] = later
    _dump(loc, lock)
    # 2026-12-21 binding (refs NFL-49): the LOCK no longer binds its packet, but the row cites an
    # immutable git packet whose own pull/generation timestamps are strictly pre-kickoff and whose
    # selection, price and final result reproduce, so it is exact via the cited packet.
    exact, excluded = _collect(tmp_path, res, [row], elected)
    assert len(exact) == 1 and not excluded and exact[0]["binding"].startswith("cited_packet")


def test_one_game_not_independent_no_matter_how_many_book_prices():
    s = {"game_id": GAME, "week": 13, "market": "team:spread", "win": True, "break_even": 0.5}
    m = next(x for x in R.market_table([s] * 100) if x["market"] == "team:spread")
    assert m["spots"] == 100 and m["independent_games"] == 1 and m["ci95_points"] is None
    assert m["checks"]["ci_lower>0"] is False and m["live"] is False


def test_game_bootstrap_preserves_spot_weight_with_uneven_game_sizes():
    clusters = {"small": [-0.5], "large": [0.5]*9}
    assert R._game_boot_ci(clusters, n=1000) == (-0.5, 0.5)


def test_official_player_final_is_reproduced_but_pregame_box_and_wrong_stat_refused(tmp_path):
    team = lambda abbr, role, score: {"homeAway": role, "score": score, "team": {"abbreviation": abbr}}
    box = {"game_id": GAME, "event": "401", "retrieved_utc": FINAL,
           "sha256_full_response": "a"*64,
           "url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401",
           "header": {"competitions": [{"date": KICKOFF, "status": {"type": {"completed": True, "name": "STATUS_FINAL"}},
                                        "competitors": [team("LA","home","25"), team("KC","away","21")]}]},
           "boxscore": {"players": [{"team": {"abbreviation": "KC"}, "statistics": [{
               "name": "receiving", "labels": ["REC", "YDS", "TGTS"], "athletes": [
                   {"athlete": {"id": "1", "displayName": "Synthetic Player"}, "stats": ["4","41","7"]}
               ]}]}]}}
    p = tmp_path/"grading/results/sources/market_evidence_final"/f"espn_summary_{GAME}_401.json"
    score = {"final": {"status": "STATUS_FINAL", "kickoff_espn_utc": KICKOFF, "espn_event": "401",
                       "home_score": 25, "away_score": 21}}
    row = {"kind": "flagged_prop", "game_id": GAME, "market_type": "receiving_yards", "side": "Over",
           "player": "Synthetic Player", "team": "KC", "bet_line": {"value": 40.5}, "actual": {"value": 41}}
    assert M._verified_result(tmp_path, score, row, {}) is None
    file_hash = _dump(p, box)
    assert M._verified_result(tmp_path, score, row, {}) is None
    _dump(p.parent/"RECOVERY_MANIFEST.json", {"schema": "nfl-market-final-actuals-recovery/1",
          "events": [{"file": p.name, "sha256_saved_header_boxscore": file_hash, "sha256_full_response": "a"*64}]})
    assert M._verified_result(tmp_path, score, row, {}) == "win"
    assert M._verified_result(tmp_path, score, dict(row, actual={"value": 40}), {}) is None
    box["retrieved_utc"] = PRICE
    _dump(p, box)
    assert M._verified_result(tmp_path, score, row, {}) is None


def _refresh_after_lock(root, retrieved, generated, commit_date, price=-110):
    """Commit a later packet refresh (different bytes) and point the grading row at it."""
    packet_rel = f"pregame/packets/{GAME}/packet.json"
    p = json.loads((root/packet_rel).read_text())
    p["generated_utc"] = generated
    p["books"]["retrieved_utc"] = retrieved
    p["books"]["markets"]["spread"]["books"]["fanduel"]["prices"] = {"LA": price, "KC": -110}
    p["refresh_marker"] = retrieved
    _dump(root/packet_rel, p)
    _git(root, "add", packet_rel)
    _git(root, "commit", "-qm", "Post-lock pregame refresh", date=commit_date)
    return _git(root, "rev-parse", "HEAD"), packet_rel


def test_quote_pulled_after_lock_but_before_kickoff_counts_when_cited_packet_is_pregame(tmp_path):
    res, row, elected, _, _ = _inputs(tmp_path)
    ref, rel = _refresh_after_lock(tmp_path, "2026-12-03T22:30:00Z", "2026-12-03T22:31:00Z", "2026-12-03T22:32:00Z")
    late = dict(row, packet={"source": f"git:{ref}:{rel}"},
                bet_price=dict(row["bet_price"], pulled_utc="2026-12-03T22:30:00Z"),
                bet_line=dict(row["bet_line"], pulled_utc="2026-12-03T22:30:00Z"))
    exact, excluded = _collect(tmp_path, res, [late], elected)
    assert len(exact) == 1 and not excluded
    assert exact[0]["quote_after_lock"] is True
    assert exact[0]["binding"] == "cited_packet_committed_before_kickoff"


def test_post_kickoff_quote_unapproved_book_and_post_kickoff_packet_stay_excluded(tmp_path):
    res, row, elected, _, _ = _inputs(tmp_path)
    ref, rel = _refresh_after_lock(tmp_path, "2026-12-04T01:20:00Z", "2026-12-04T01:21:00Z", "2026-12-04T01:22:00Z")
    after_ko = dict(row, packet={"source": f"git:{ref}:{rel}"},
                    bet_price=dict(row["bet_price"], pulled_utc="2026-12-04T01:20:00Z"),
                    bet_line=dict(row["bet_line"], pulled_utc="2026-12-04T01:20:00Z"))
    exact, excluded = _collect(tmp_path, res, [after_ko], elected)
    assert not exact and excluded == {"quote_at_or_after_kickoff": 1}
    exact, excluded = _collect(tmp_path, res, [dict(row, book="bovada"), dict(row, book="betrivers")], elected)
    assert not exact and excluded == {"unapproved_book": 2}
    # Pulled before kickoff, but the cited packet itself was generated after kickoff: no pre-kickoff proof.
    pre = dict(after_ko, bet_price=dict(row["bet_price"], pulled_utc="2026-12-03T23:00:00Z"),
               bet_line=dict(row["bet_line"], pulled_utc="2026-12-03T23:00:00Z"))
    exact, excluded = _collect(tmp_path, res, [pre], elected)
    assert not exact and excluded == {"unverified_pregame_timing": 1}
