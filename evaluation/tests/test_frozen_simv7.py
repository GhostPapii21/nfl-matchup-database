"""Pre-kickoff freeze and the SIM V7 readiness gate, end to end in a throwaway git repository."""
import gzip
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import pytest

from evaluation import frozen_simv7 as S
from evaluation import prekickoff_freeze as F
from evaluation import readiness as R

GID, AWAY, HOME = "2026_16_SF_KC", "SF", "KC"
KICK = datetime(2026, 12, 27, 21, 25, tzinfo=timezone.utc)
T75 = KICK - timedelta(minutes=75)
iso = lambda d: d.isoformat()


def put(path, doc, gz=False):
    raw = (json.dumps(doc, sort_keys=True) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(raw, mtime=0) if gz else raw)
    return sha256(path.read_bytes()).hexdigest()


def git(root, *args, at=T75):
    env = {**os.environ, **{f"GIT_{w}_{k}": v for w in ("AUTHOR", "COMMITTER")
                            for k, v in (("NAME", "t"), ("EMAIL", "t@example.test"), ("DATE", iso(at)))}}
    return subprocess.run(["git", "-C", str(root), *args], env=env, check=True, capture_output=True, text=True).stdout.strip()


def dist(*q):
    return dict(zip(("p5", "p10", "p15", "p20", "p25", "median", "p75", "p90", "p95"), q))


def row(book, market, player, side, line, price, **k):
    return {"book": book, "market": market, "player": player, "side": side, "line": line, "american": price, **k}


ROWS = [r for book, over, under in (("fanduel", -110, -110), ("draftkings", -105, -115), ("betmgm", -112, -108), ("bovada", 400, 400))
        for r in (row(book, "receiving_yards", "Travis Kelce", "Over", 40.5, over), row(book, "receiving_yards", "Travis Kelce", "Under", 40.5, under))]


def world(root, *, kick=KICK, gid=GID, actives="CONFIRMED", rows=ROWS, as_of=None, retrieved=None):
    """Every input a real game day has, for one game."""
    season, week, away, home = gid.split("_")
    as_of, retrieved = as_of or kick - timedelta(minutes=80), retrieved or kick - timedelta(minutes=85)
    et = kick.astimezone(F.ET)
    put(root / f"data/schedule/nfl_official_schedule_{season}_{week}.json", {"as_of": iso(kick - timedelta(days=5)), "games": {gid: iso(kick)}})
    h = put(root / f"phase15/inactives/{gid}/inactives_1.json", {"game_id": gid, "kickoff_utc": iso(kick), "retrieved_utc": iso(kick - timedelta(minutes=88)), "teams": {}})
    rec = {"game_id": gid, "execution_status": "OK", "scenario": "unconditional"}
    sim = {"meta": {"engine": "sim_v7.4.0-test", "game": {"game_id": gid},
                    "input_manifest": {"mode": "CURRENT_WEEK", "game_id": gid, "as_of": iso(as_of), "kickoff_utc": iso(kick),
                                       "inputs": {f"pbp_{season}": {"max_game_date_used": f"{et - timedelta(days=6):%Y-%m-%d}"}}},
                    "personnel_receipts": {"teams": {t: {"actives": {"status": actives, "file_sha256": h}} for t in (away, home)}}},
           "records": [{**rec, "method": m, "scenario": s, "trial_count": 100000} for m in ("mc", "gr") for s in F.SCRIPTS],
           "unconditional_records": [
               {**rec, "method": "mc", "trial_count": 99999, "player_id": None, "market": "total_points", "distribution": dist(28, 32, 35, 37, 39, 47, 55, 62, 67)},
               {**rec, "method": "mc", "trial_count": 100000, "player_id": None, "market": "home_margin", "distribution": dist(-22, -17, -14, -11, -9, 0, 9, 17, 22)}],
           "ensemble_records": [{**rec, "method": "ensemble", "player_id": "1", "player_name": "Travis Kelce", "team": home, "market": "rec_yds",
                                 "distribution": dist(30, 38, 42, 45, 50, 70, 90, 110, 130), "audit_threshold_probabilities": []}]}
    run = root / f"game_artifacts/{season}/week_{week}/{gid}/runs/20261227T200500Z-pregame-aaaaaaaa"
    s = put(run / f"simulations/{gid}.sim_v7.json.gz", sim, gz=True)
    put(run / "manifest.json", {"game_id": gid, "stage": "pregame", "created_at": iso(as_of), "run_id": run.name, "tested_commit": "a" * 40,
                                "files": {f"simulations/{gid}.sim_v7.json.gz": {"sha256": s}}})
    put(root / f"pregame/packets/{gid}/packet.json", {"generated_utc": iso(as_of), "game": {"game_id": gid, "home": home, "away": away, "date": f"{et:%Y-%m-%d}", "kickoff_et": f"{et:%H:%M}"},
                                                      "books": {"markets": {}}, "matchup": {}})
    put(root / f"pregame/direct_lines/{gid}.json", {"game_id": gid, "retrieved_utc": iso(retrieved), "rows": list(rows)})
    if not (root / ".git").exists():
        git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "inputs", at=as_of)
    return sim


def final(root, *, yards=88, home_pts=24, away_pts=20, kick=KICK, gid=GID, name="Travis Kelce"):
    _, _, away, home = gid.split("_")
    put(root / f"grading/results/sources/espn_summary_{gid}_401.json", {
        "game_id": gid, "event": "401", "url": "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401",
        "retrieved_utc": iso(kick + timedelta(hours=5)), "sha256_full_response": "a" * 64,
        "header": {"competitions": [{"date": iso(kick), "status": {"type": {"completed": True, "name": "STATUS_FINAL"}},
                                     "competitors": [{"homeAway": "home", "team": {"abbreviation": home}, "score": str(home_pts)},
                                                     {"homeAway": "away", "team": {"abbreviation": away}, "score": str(away_pts)}]}]},
        "boxscore": {"players": [{"team": {"abbreviation": home}, "statistics": [{"name": "receiving", "labels": ["REC", "YDS", "TGTS"], "athletes": [
            {"athlete": {"id": "9", "displayName": name}, "stats": ["7", str(yards), "9"]}]}]}]}})


@pytest.fixture
def at(monkeypatch):
    def set_(when):
        monkeypatch.setattr(F, "_now", lambda: when)
    set_(T75)
    return set_


@pytest.fixture
def frozen(tmp_path, at):
    world(tmp_path)
    return tmp_path, F.freeze(GID, tmp_path)


def commit(root, when=T75 + timedelta(minutes=1)):
    git(root, "add", "-A")
    git(root, "commit", "-qm", "freeze", at=when)


def rewrite(snapshot, change):
    """What a careful forger does: edit the manifest and recompute its own hash."""
    p = snapshot / "MANIFEST.json"
    m = json.loads(p.read_text())
    change(m)
    m["manifest_sha256"] = F.manifest_digest(m)
    p.chmod(0o644)
    p.write_text(json.dumps(m))


# ---------------------------------------------------------------------------------------------------- the freeze
@pytest.mark.parametrize("seconds,want", [(5401, "EARLY"), (5400, "IN_WINDOW"), (4500, "IN_WINDOW"), (3600, "IN_WINDOW"), (3599, "LATE"), (1, "LATE"), (0, "POST_KICKOFF"), (-1, "POST_KICKOFF")])
def test_window_edges(seconds, want):
    assert F.window_class(KICK - timedelta(seconds=seconds), KICK) == want


def test_eastern_time_follows_daylight_saving():
    assert iso(F.et_wall_clock("2026-10-25", "13:00")) == "2026-10-25T17:00:00+00:00"
    assert iso(F.et_wall_clock("2026-11-01", "13:00")) == "2026-11-01T18:00:00+00:00"      # clocks went back that morning
    k = datetime(2027, 3, 14, 18, 0, tzinfo=timezone.utc)
    assert F.timing(k - timedelta(hours=12), k)["frozen_at_et"].endswith("-05:00") and F.timing(k, k)["kickoff_et"].endswith("-04:00")
    assert F.timing(k - timedelta(hours=12), k)["lead_minutes"] == 720
    assert F.utc("2026-12-27T21:25:00") is None                                             # no offset, no guess


def test_snapshot_records_times_hashes_and_commit(frozen):
    root, d = frozen
    m, docs = F.load(d)
    assert F.verify(d, root) == [] and m["credit_problems_at_freeze"] == []
    assert m["timing"] == {"frozen_at_utc": "2026-12-27T20:10:00+00:00", "frozen_at_et": "2026-12-27T15:10:00-05:00", "kickoff_utc": "2026-12-27T21:25:00+00:00",
                           "kickoff_et": "2026-12-27T16:25:00-05:00", "lead_minutes": 75.0, "window": "IN_WINDOW"}
    assert set(m["files"]) == {"sim_v7", "packet", "bundle_manifest", "quotes", "inactives"} and m["projection_ready"] is False
    assert m["provenance"]["git_commit"] == git(root, "rev-parse", "HEAD") and m["provenance"]["code_dirty"] is False
    assert not os.stat(d / "sim_v7.json.gz").st_mode & 0o222


def test_refuses_early_late_and_post_kickoff(tmp_path, at):
    world(tmp_path)
    for when, why in ((KICK - timedelta(minutes=91), "EARLY"), (KICK - timedelta(minutes=59), "LATE"), (KICK, "POST_KICKOFF")):
        at(when)
        with pytest.raises(F.FreezeRefused, match=why):
            F.freeze(GID, tmp_path)
    with pytest.raises(F.FreezeRefused, match="POST_KICKOFF"):
        F.freeze(GID, tmp_path, allow_outside_window=True)
    assert F.snapshots(tmp_path) == []
    at(KICK - timedelta(minutes=40))
    m, _ = F.load(F.freeze(GID, tmp_path, allow_outside_window=True))
    assert m["timing"]["window"] == "LATE" and m["credit_problems_at_freeze"] == ["OUTSIDE_60_TO_90_MINUTE_WINDOW"]


def test_clock_crossing_kickoff_while_writing_leaves_nothing(tmp_path, monkeypatch):
    world(tmp_path)
    ticks = iter([KICK - timedelta(minutes=2), KICK - timedelta(minutes=1), KICK])
    monkeypatch.setattr(F, "_now", lambda: next(ticks))
    with pytest.raises(F.FreezeRefused, match="kickoff passed"):
        F.freeze(GID, tmp_path, allow_outside_window=True)
    assert list((tmp_path / F.STORE / GID).iterdir()) == []


def test_second_freeze_is_refused_and_the_first_is_untouched(frozen, at):
    root, d = frozen
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    for when in (T75, T75 + timedelta(minutes=5)):
        at(when)
        with pytest.raises(F.FreezeRefused, match="ALREADY_FROZEN"):
            F.freeze(GID, root, allow_outside_window=True)
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before


def test_same_instant_never_overwrites(tmp_path, at):
    world(tmp_path, actives="MISSING")                  # no credit, so a retry is allowed, but not into the same folder
    F.freeze(GID, tmp_path)
    with pytest.raises(F.FreezeRefused, match="IMMUTABLE"):
        F.freeze(GID, tmp_path)


def test_packet_alone_is_not_a_forecast(tmp_path, at):
    world(tmp_path)
    shutil.rmtree(tmp_path / "game_artifacts")
    with pytest.raises(F.FreezeRefused, match="NO_PREGAME_SIM_V7_RUN"):
        F.freeze(GID, tmp_path)
    with pytest.raises(F.FreezeRefused, match="NOT_A_SIM_V7_ARTIFACT"):
        F.freeze(GID, tmp_path, sim=tmp_path / f"pregame/packets/{GID}/packet.json")


@pytest.mark.parametrize("change,why", [
    (lambda s: s["meta"]["input_manifest"].update(as_of=iso(T75 + timedelta(minutes=1))), "SIM_AS_OF"),
    (lambda s: s["meta"]["input_manifest"].update(mode="REPLAY"), "NOT_A_CURRENT_WEEK_RUN"),
    (lambda s: s["meta"]["input_manifest"].update(kickoff_utc=iso(KICK - timedelta(hours=1))), "KICKOFF_CONFLICT"),
    (lambda s: s["meta"]["input_manifest"]["inputs"]["pbp_2026"].update(max_game_date_used="2026-12-27"), "REACHES_GAME_DAY"),
    (lambda s: s["meta"]["input_manifest"].update(inputs={}), "SIM_HISTORY_UNKNOWN"),
    (lambda s: s["ensemble_records"][0].update(game_id="2026_16_HOU_PHI"), "SIM_GAME_ID_MISMATCH")])
def test_wrong_or_late_simulation_is_refused(tmp_path, at, change, why):
    sim = world(tmp_path)
    change(sim)
    put(tmp_path / "x.json", sim)
    with pytest.raises(F.FreezeRefused, match=why):
        F.freeze(GID, tmp_path, sim=tmp_path / "x.json")


def test_flexed_kickoff_uses_the_newest_schedule_and_refuses_the_old_simulation(tmp_path, at):
    world(tmp_path)
    put(tmp_path / "data/schedule/nfl_official_schedule_flex.json", {"as_of": iso(KICK - timedelta(days=1)), "games": {GID: iso(KICK - timedelta(minutes=5))}})
    with pytest.raises(F.FreezeRefused, match="KICKOFF_CONFLICT"):
        F.freeze(GID, tmp_path)
    (tmp_path / "data/schedule/nfl_official_schedule_flex.json").unlink()
    (tmp_path / "data/schedule/nfl_official_schedule_2026_16.json").unlink()
    with pytest.raises(F.FreezeRefused, match="KICKOFF_UNKNOWN"):
        F.freeze(GID, tmp_path)


def test_bundle_file_that_does_not_match_its_manifest_is_refused(tmp_path, at):
    sim = world(tmp_path)
    sim["ensemble_records"][0]["distribution"]["median"] = 5
    put(next(tmp_path.glob("game_artifacts/**/*.sim_v7.json.gz")), sim, gz=True)
    with pytest.raises(F.FreezeRefused, match="BUNDLE_DOES_NOT_MATCH"):
        F.freeze(GID, tmp_path)


def test_tampering_is_caught(frozen, tmp_path):
    root, d = frozen
    def broken(edit):
        copy = root / "copy" / GID / d.name
        shutil.rmtree(root / "copy", ignore_errors=True)
        shutil.copytree(d, copy)
        edit(copy)
        return F.verify(copy, root)
    assert broken(lambda c: None) == []
    sim = c = d / "sim_v7.json.gz"
    def swap(c):
        (c / "sim_v7.json.gz").chmod(0o644)
        (c / "sim_v7.json.gz").write_bytes(gzip.compress(gzip.decompress(sim.read_bytes()).replace(b'"median": 70', b'"median": 71'), mtime=0))
    assert broken(swap) == ["PAYLOAD_HASH_MISMATCH: sim_v7"]
    def swap_and_rehash(c):
        swap(c)
        raw = (c / "sim_v7.json.gz").read_bytes()
        rewrite(c, lambda m: m["files"]["sim_v7"].update(sha256=F.sha(raw), content_sha256=F.sha(gzip.decompress(raw)), source_sha256=F.sha(raw)))
    assert "SIM_DOES_NOT_MATCH_ITS_BUNDLE" in broken(swap_and_rehash)
    assert "FILE_NOT_IN_MANIFEST: note.txt" in broken(lambda c: (c / "note.txt").write_text("x"))
    assert "FILE_MISSING: packet.json.gz" in broken(lambda c: (c / "packet.json.gz").unlink())
    assert "TIMING_FIELDS_DISAGREE" in broken(lambda c: rewrite(c, lambda m: m["timing"].update(lead_minutes=80)))
    assert "IDENTITY_DOES_NOT_MATCH_ITS_FOLDER" in broken(lambda c: rewrite(c, lambda m: m["timing"].update(F.timing(T75 - timedelta(minutes=1), KICK))))
    assert "FROZEN_AT_OR_AFTER_KICKOFF" in broken(lambda c: rewrite(c, lambda m: m["timing"].update(F.timing(KICK, KICK))))
    assert "CLAIMS_READINESS" in broken(lambda c: rewrite(c, lambda m: m.update(projection_ready=True)))
    assert "REQUIRED_PAYLOAD_MISSING_OR_UNKNOWN_ROLE" in broken(lambda c: rewrite(c, lambda m: m["files"].pop("sim_v7")))
    assert broken(lambda c: (c / "MANIFEST.json").unlink())[0].startswith("UNREADABLE")


def test_no_credit_without_inactives_or_from_a_hand_picked_file(tmp_path, at):
    sim = world(tmp_path, actives="MISSING")
    m, _ = F.load(F.freeze(GID, tmp_path))
    assert m["credit_problems_at_freeze"] == ["SIM_RAN_WITHOUT_BOTH_OFFICIAL_INACTIVES"]
    at(T75 + timedelta(minutes=1))
    put(tmp_path / "scenario.json", sim)
    m, _ = F.load(F.freeze(GID, tmp_path, sim=tmp_path / "scenario.json"))
    assert "SIM_NOT_FROM_A_PREGAME_BUNDLE" in m["credit_problems_at_freeze"]


def test_credit_rules_one_by_one(frozen):
    root, d = frozen
    m, docs = F.load(d)
    def why(edit):
        a, b = json.loads(json.dumps([m, docs]))
        edit(a, b)
        return F.credit_problems(a, b)
    assert why(lambda a, b: None) == []                                                    # 99,999 in the mixture is fine
    assert why(lambda a, b: b["sim_v7"]["records"][4].update(trial_count=4000)) == ["FEWER_THAN_100000_TRIALS"]
    assert why(lambda a, b: b["sim_v7"].pop("records")) == ["FEWER_THAN_100000_TRIALS"]
    one = lambda a, b: b["sim_v7"]["meta"]["personnel_receipts"]["teams"]["SF"]["actives"].update(status="MISSING")
    assert why(one) == ["SIM_RAN_WITHOUT_BOTH_OFFICIAL_INACTIVES"]
    assert why(lambda a, b: a.update(inactives_sha256_seen=[])) == ["SIM_INACTIVES_FILE_NOT_ON_RECORD"]
    assert why(lambda a, b: a["provenance"].update(code_dirty=True)) == why(lambda a, b: a["provenance"].update(code_dirty=None)) == ["CODE_DIRTY_OR_UNKNOWN"]
    assert why(lambda a, b: a["provenance"].update(git_commit=None)) == ["GIT_COMMIT_UNKNOWN"]


def test_edited_program_code_is_recorded_as_dirty(tmp_path, at):
    world(tmp_path)
    (tmp_path / "engines/sim_v7").mkdir(parents=True)
    (tmp_path / "engines/sim_v7/engine.py").write_text("x = 1\n")
    assert F.load(F.freeze(GID, tmp_path))[0]["credit_problems_at_freeze"] == ["CODE_DIRTY_OR_UNKNOWN"]


def test_nothing_from_after_the_freeze_is_read(tmp_path, at):
    world(tmp_path)
    later = T75 + timedelta(minutes=5)
    put(tmp_path / f"phase15/inactives/{GID}/inactives_2.json", {"game_id": GID, "kickoff_utc": iso(KICK), "retrieved_utc": iso(later)})
    assert F.newest_inactives(tmp_path, GID, T75).name == "inactives_1.json"
    run = next(tmp_path.glob("game_artifacts/*/*/*/runs/*"))
    newer = run.with_name("20261227T201500Z-pregame-bbbbbbbb")
    shutil.copytree(run, newer)
    put(newer / "manifest.json", {**json.loads((run / "manifest.json").read_text()), "created_at": iso(later)})
    assert F.newest_run(tmp_path, GID, T75)[0].parents[1] == run and F.newest_run(tmp_path, GID, later)[0].parents[1] == newer
    put(tmp_path / f"pregame/direct_lines/{GID}.json", {"game_id": GID, "retrieved_utc": iso(later), "rows": []})
    with pytest.raises(F.FreezeRefused, match="QUOTES_WRONG_GAME_OR_AFTER_FREEZE"):
        F.freeze(GID, tmp_path)
    assert S.quotes({"quotes": {"retrieved_utc": iso(later), "rows": ROWS[:1]}}, T75) == ([], {"quote_time_unknown_or_after_freeze": 1})


def test_kickoff_moved_earlier_than_the_freeze(frozen):
    root, d = frozen
    put(root / "data/schedule/nfl_official_schedule_late.json", {"as_of": iso(KICK), "games": {GID: iso(T75 - timedelta(minutes=1))}})
    assert F.verify(d, root) == ["FROZEN_AFTER_THE_LATEST_OFFICIAL_KICKOFF"]


def test_anchor_needs_the_committed_bytes(frozen):
    root, d = frozen
    commit(root)
    added, _ = F.git_history(root)
    assert F.anchored(d, root, added)
    rewrite(d, lambda m: m.update(note="edited"))
    assert not F.anchored(d, root, added)


def test_first_eligible_snapshot_is_elected_even_if_a_second_exists(frozen, tmp_path):
    root, d = frozen
    os.rename(d, root / "aside")
    F._now = lambda: T75 + timedelta(minutes=5)                                            # undone by the "at" fixture
    second = F.freeze(GID, root)
    os.rename(root / "aside", d)
    commit(root, T75 + timedelta(minutes=6))
    final(root)
    spots, _, rep = S.collect(root, 10)
    assert {s["snapshot"] for s in spots} == {d.relative_to(root).as_posix()}
    assert rep["not_elected"] == {second.relative_to(root).as_posix(): ["A_FIRST_SNAPSHOT_IS_ALREADY_ELECTED"]}


def test_no_pick_without_an_edge_and_no_guess_between_two_players(frozen):
    root, d = frozen
    m, docs = F.load(d)
    docs["quotes"]["rows"] = [row("fanduel", "receiving_yards", "Travis Kelce", s, 69.5, -115) for s in ("Over", "Under")]
    out, drop = S.picks(m, docs)
    assert out == [] and drop["no_pick_beats_break_even"] == 1
    docs["quotes"]["rows"] = ROWS
    docs["sim_v7"]["ensemble_records"].append({**docs["sim_v7"]["ensemble_records"][0], "player_id": "2", "team": "SF"})
    out, drop = S.picks(m, docs)
    assert out == [] and drop["no_single_sim_v7_player_record"] == 1


def test_missing_ensemble_never_falls_back_to_another_method(frozen):
    root, d = frozen
    m, docs = F.load(d)
    r = docs["sim_v7"]["ensemble_records"].pop()
    docs["sim_v7"]["unconditional_records"].append({**r, "method": "mc", "trial_count": 100000})
    assert S.picks(m, docs)[0] == []


def test_freeze_due_freezes_only_games_in_the_window(tmp_path, at):
    world(tmp_path)
    assert [r["status"] for r in F.freeze_due(tmp_path)] == ["FROZEN"]
    assert [r["status"] for r in F.freeze_due(tmp_path)] == ["ALREADY_FROZEN"]
    at(KICK - timedelta(minutes=30))
    assert F.freeze_due(tmp_path) == []


def test_one_broken_game_does_not_stop_the_others(tmp_path, at):
    world(tmp_path)
    world(tmp_path, gid="2026_16_ARI_NO")
    p = tmp_path / "data/schedule/nfl_official_schedule_2026_16.json"
    put(p, {"as_of": iso(KICK - timedelta(days=5)), "games": {g: iso(KICK) for g in (GID, "2026_16_ARI_NO")}})
    put(tmp_path / "pregame/packets/2026_16_ARI_NO/packet.json", {"game": "broken"})
    assert {r["game_id"]: r["status"] for r in F.freeze_due(tmp_path)} == {"2026_16_ARI_NO": "REFUSED", GID: "FROZEN"}


# ---------------------------------------------------------------------------------------------------- the gate
def test_a_frozen_pick_is_graded_once_at_the_best_approved_price(frozen):
    root, _ = frozen
    commit(root)
    final(root)
    spots, acc, rep = S.collect(root, 10)
    assert [(s["market"], s["side"], s["book"], s["price"], s["win"], s["actual"]) for s in spots] == [("main:receiving_yards", "Over", "draftkings", -105, True, 88)]
    assert spots[0]["p_model"] == 0.85 and spots[0]["evidence_source"] == "FROZEN_SIM_V7"       # p15 is 42, so P(over 40.5) >= 85%
    assert rep["elected_games"] == [GID] and rep["exclusions"]["unapproved_book"] == 2 and rep["integrity_failures"] == []
    assert acc[0]["error"] == 18 and acc[0]["in80"] and acc[0]["packet_error"] is None


def test_loss_push_and_unproven_player(frozen):
    root, _ = frozen
    commit(root)
    final(root, yards=12)
    assert S.collect(root, 10)[0][0]["win"] is False
    final(root, name="Someone Else")
    spots, _, rep = S.collect(root, 10)
    assert spots == [] and rep["picks_with_unproven_result"] == 1                                # not a win, not a zero
    assert S.settle({"side": "Over", "line": 40.0, "market": "main:x"}, 40) == "push"


@pytest.mark.parametrize("when", [None, KICK, KICK + timedelta(hours=4)])
def test_snapshot_not_committed_before_kickoff_earns_nothing(frozen, when):
    root, d = frozen
    if when:
        commit(root, when)
    final(root)
    spots, _, rep = S.collect(root, 10)
    assert spots == [] and rep["not_elected"] == {d.relative_to(root).as_posix(): ["NOT_COMMITTED_BEFORE_KICKOFF"]}


def test_a_perfect_backdated_forgery_still_fails(tmp_path, at):
    """Right hashes, right folder, right clock fields, made after the game: only git can tell, and it does."""
    world(tmp_path)
    F.freeze(GID, tmp_path)
    assert F.verify(F.snapshots(tmp_path)[0], tmp_path) == []
    commit(tmp_path, KICK + timedelta(days=1))
    final(tmp_path)
    assert S.collect(tmp_path, 10)[0] == []


def test_a_backdated_commit_on_top_of_later_history_is_not_believed(frozen):
    root, _ = frozen
    git(root, "commit", "--allow-empty", "-qm", "hourly bot commit", at=KICK + timedelta(hours=5))
    commit(root, T75 + timedelta(minutes=1))                       # GIT_COMMITTER_DATE set to before kickoff
    final(root)
    spots, _, rep = S.collect(root, 10)
    assert spots == [] and ["NOT_COMMITTED_BEFORE_KICKOFF"] in rep["not_elected"].values()


def test_shallow_clone_counts_nothing(frozen, tmp_path_factory):
    root, _ = frozen
    commit(root)
    final(root)
    copy = tmp_path_factory.mktemp("clone") / "c"
    subprocess.run(["git", "clone", "-q", "--depth=1", root.as_uri(), str(copy)], check=True)
    shutil.copytree(root / "grading", copy / "grading")
    assert len(S.collect(root, 10)[0]) == 1 and S.collect(copy, 10)[0] == []


def test_restoring_a_deleted_snapshot_clears_the_block(frozen):
    root, d = frozen
    commit(root)
    git(root, "rm", "-rq", str(d))
    git(root, "commit", "-qm", "mistake", at=T75 + timedelta(minutes=2))
    git(root, "revert", "--no-edit", "HEAD", at=T75 + timedelta(minutes=3))
    final(root)
    spots, _, rep = S.collect(root, 10)
    assert len(spots) == 1 and rep["integrity_failures"] == []


def test_played_games_without_a_snapshot_are_listed(frozen):
    root, _ = frozen
    commit(root)
    put(root / "data/schedule/nfl_official_schedule_2026_17.json", {"as_of": iso(KICK), "games": {"2026_17_SEA_CAR": iso(KICK + timedelta(days=7))}})
    assert S.collect(root, 10, KICK + timedelta(days=1))[2]["played_games_without_a_counted_snapshot"] == []
    assert S.collect(root, 10, KICK + timedelta(days=8))[2]["played_games_without_a_counted_snapshot"] == ["2026_17_SEA_CAR"]


def test_deleting_or_changing_a_committed_snapshot_blocks_every_tier(frozen, monkeypatch):
    root, d = frozen
    commit(root)
    git(root, "rm", "-rq", str(d))
    git(root, "commit", "-qm", "lose the loser", at=KICK + timedelta(hours=5))
    assert "CHANGED_OR_DELETED" in S.collect(root, 10)[2]["integrity_failures"][0]["problems"][0]
    rows, _, rep = R.frozen_simv7_table(root)
    assert rep["blocked"] and {r["tier"] for r in rows} == {"fail"}


def test_game_that_moved_after_the_freeze_is_not_counted(frozen):
    root, _ = frozen
    commit(root)
    final(root, kick=KICK + timedelta(hours=3))
    spots, _, rep = S.collect(root, 10)
    assert spots == [] and ["ACTUAL_KICKOFF_UNKNOWN_OR_OUTSIDE_THE_WINDOW"] in rep["not_elected"].values()


def test_unsettled_game_blocks_after_36_hours(frozen):
    root, _ = frozen
    commit(root)
    assert R.frozen_simv7_table(root, KICK + timedelta(hours=5))[2]["blocked"] == []
    assert "not settled" in R.frozen_simv7_table(root, KICK + timedelta(hours=37))[2]["blocked"][0]


def test_old_quotes_and_seen_weeks_are_not_used(tmp_path, at):
    world(tmp_path, retrieved=T75 - timedelta(hours=6, seconds=1))
    F.freeze(GID, tmp_path)
    commit(tmp_path)
    final(tmp_path)
    spots, _, rep = S.collect(tmp_path, 10)
    assert spots == [] and rep["exclusions"]["quote_older_than_6h_at_freeze"] == 6
    assert ["SEEN_WEEK"] in S.collect(tmp_path, 17)[2]["not_elected"].values()


def test_stored_percentiles_never_overstate_a_probability():
    import numpy as np
    rng = np.random.default_rng(3)
    keys = {"p5": 5, "p10": 10, "p15": 15, "p20": 20, "p25": 25, "median": 50, "p75": 75, "p90": 90, "p95": 95}
    for draws in (rng.poisson(4, 100000), np.maximum(0, rng.normal(40, 30, 100000)).round(), rng.normal(0, 13, 100000).round()):
        rec = {"distribution": {k: float(np.percentile(draws, v)) for k, v in keys.items()},
               "audit_threshold_probabilities": [{"threshold": t, "event": "stat_gte_threshold", "probability": float((draws >= t).mean())} for t in (2, 6, 25, 50)]}
        for line in np.arange(-30, 120, 0.5):
            assert S.guaranteed(rec, line, "Over") <= (draws > line).mean() + 1e-4
            assert S.guaranteed(rec, line, "Under") <= (draws < line).mean() + 1e-4
            assert S.guaranteed(S.flip(rec), line, "Over") <= (-draws > line).mean() + 1e-4


def _q(side, line, price, book="fanduel", alt=False, market="receiving_yards"):
    return {"market": market, "player": None, "side": side, "line": line, "price": price, "book": book, "alt": alt}


def test_alt_overs_follow_the_approved_workflow():
    rec = {"distribution": dist(10, 15, 18, 22, 26, 36, 50, 62, 75)}
    main = [_q("Over", 44.5, -110), _q("Under", 44.5, -110)]
    low = S.pick_alt_over("receiving_yards", main + [_q("Over", x, p, alt=True) for x, p in ((14.5, -400), (24.5, -200), (34.5, -110), (54.5, 200))], rec)
    assert (low["direction"], low["line"]) == ("safer_below", 24.5)            # 34.5 proves only 50%, short of 52.4%
    main = [_q("Over", 24.5, -110), _q("Under", 24.5, -110)]
    up = S.pick_alt_over("receiving_yards", main + [_q("Over", x, p, alt=True) for x, p in ((14.5, -300), (34.5, 105), (49.5, 330))], rec)
    assert (up["direction"], up["line"]) == ("upside_above", 34.5)
    assert S.pick_alt_over("receiving_yards", [_q("Over", 34.5, 105, alt=True)], rec) is None    # no main line, no call


def test_spreads_are_read_from_each_teams_own_line():
    margin = {"distribution": dist(-10, -6, -3, -1, 1, 7, 13, 18, 22)}                           # home by 7
    rows = [_q("KC", -3.0, -110, market="spread"), _q("SF", 3.0, -110, market="spread"),
            _q("KC", 1.5, -190, alt=True, market="spread"), _q("SF", 9.5, -300, alt=True, market="spread")]
    p = S.pick_alt_spread(rows, margin, "KC", "SF")
    assert (p["side"], p["line"], p["p_model"]) == ("KC", 1.5, 0.80)
    assert S.settle({"side": "KC", "line": -3.0, "market": "main:spread"}, 4) == "win" and S.settle({"side": "SF", "line": 3.0, "market": "main:spread"}, -4) == "loss"
    assert S.settle({"side": "SF", "line": None, "market": "main:moneyline"}, -4) == "loss"
    dog = S.pick_alt_spread([_q("KC", -3.0, -110, market="spread"), _q("SF", 3.0, -110, market="spread"), _q("SF", 6.5, -200, alt=True, market="spread")],
                            {"distribution": dist(-22, -18, -13, -10, -8, -7, -1, 6, 10)}, "KC", "SF")
    assert (dog["side"], dog["p_model"]) == ("SF", 0.90)


def test_fanduel_team_names_alternates_and_reference_rows():
    rows = [row("fanduel", "spread", None, "San Francisco 49ers", -3.0, -115, mname="Spread"), row("fanduel", "spread", None, "San Francisco 49ers", 2.5, -300, mname="Alternate Spread"),
            row("draftkings", "spread", None, "SF", -3.0, -110, reference_only=True), row("consensus", "spread", None, "SF", -3.0, -110)]
    out, drop = S.quotes({"quotes": {"retrieved_utc": iso(T75), "rows": rows}}, T75)
    assert [(q["side"], q["alt"]) for q in out] == [("SF", False), ("SF", True)] and drop == {"unapproved_book": 1}


def test_packet_prices_are_used_only_without_a_direct_capture():
    m = {"spread": {"books": {b: {"line": 3.0, "prices": {"KC": -105, "SF": -115}, "last_update": iso(T75)} for b in ("pinnacle", "bet365")}}}
    out, drop = S.quotes({"packet": {"game": {"home": "KC"}, "books": {"markets": m}}}, T75)
    assert [(q["side"], q["line"], q["book"]) for q in out] == [("KC", 3.0, "pinnacle"), ("SF", -3.0, "pinnacle")] and drop == {"unapproved_book": 2}


def _spots(weeks, wins=8, of=10, market="main:receptions"):
    return [{"game_id": f"2026_{w}_A_B{g}", "week": w, "market": market, "win": i < wins, "price": -110, "break_even": R.break_even(-110)}
            for w in weeks for g in range(2) for i in range(of // 2 * (g + 1) - of // 2, of // 2 * (g + 1))]


def _table(monkeypatch, spots, **report):
    base = {"snapshots": 1, "elected_games": [], "integrity_failures": [], "not_elected": {}, "played_games_without_a_counted_snapshot": [], "unsettled_games": [], "exclusions": {}, "picks_with_unproven_result": 0, "unproven_results": []}
    monkeypatch.setattr(S, "collect", lambda *a: (spots, [], {**base, **report}))
    return {r["market"]: r for r in R.frozen_simv7_table(R.ROOT)[0]}


def test_tiers_can_be_reached_and_pilot_never_counts_as_live(monkeypatch):
    four = _table(monkeypatch, _spots((10, 11, 12, 13), wins=9))["main:receptions"]
    assert four["tier"] == "full_live" and four["live"]
    three = _table(monkeypatch, _spots((10, 11, 12), wins=9))["main:receptions"]
    assert three["tier"] == "pilot" and not three["live"]
    p3 = next(p for p in R.pillars(R.ROOT, [three]) if "P3" in p["pillar"])
    assert any("no market meets" in b for b in p3["blockers"])
    bad = _table(monkeypatch, _spots((10, 11, 12, 13), wins=9), integrity_failures=[{"snapshot": "x", "problems": ["y"]}])["main:receptions"]
    assert bad["tier"] == "fail" and not bad["live"]
    lost = _table(monkeypatch, _spots((10, 11, 12, 13), wins=9), unproven_results=[{"market": "main:receptions", "break_even": 0.5}] * 10)["main:receptions"]
    assert lost["edge_points_if_unproven_lost"] < lost["edge_points"] and lost["unproven_results"] == 10


def test_packet_baseline_rows_cannot_open_the_gate():
    winning = {"market": "prop:receptions", "live": True}
    blockers = lambda r: next(p for p in R.pillars(R.ROOT, [r]) if "P3" in p["pillar"])["blockers"]
    assert any("no market meets" in b for b in blockers(winning))
    assert any("no market meets" in b for b in blockers({**winning, "evidence_source": "PACKET_BASELINE"}))
    assert not any("no market meets" in b for b in blockers({**winning, "evidence_source": "FROZEN_SIM_V7"}))


def test_repository_today_fails_closed():
    r = R.evaluate()
    assert r["graded_forecast"] == "FROZEN_SIM_V7" and r["projection_ready_flag"] is False and r["projection_ready_may_flip"] is False
    assert {m["evidence_source"] for m in r["markets"]} == {"FROZEN_SIM_V7"} and [m["market"] for m in r["markets"]] == ["ALL", *S.MARKETS]
    assert not any(m["live"] for m in r["packet_baseline_reference"]) and {m["tier"] for m in r["packet_baseline_reference"]} == {"reference_only"}
    assert "Packet baseline (reference only" in R.render(r)
    assert r["frozen_simv7"]["integrity_failures"] == [] and r["frozen_simv7"]["error"] is None
