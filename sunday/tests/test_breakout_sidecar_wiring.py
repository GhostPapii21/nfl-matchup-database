"""The pregame CLI admits separate research only from scoped evidence."""
from datetime import timedelta
import hashlib
import json

from personnel.ledger import Availability, Evidence, PersonnelPlayer, RosterStatus, build_snapshot
from sunday import cli, execute, kickoff, stack
from sunday.tests.test_sunday import AS_OF, STAMP, GID, iso, _repo


def _fixture(tmp_path):
    repo = _repo(tmp_path)
    out = tmp_path / "breakout-output"
    capture = repo / kickoff.NFL_SCHEDULE_REL
    capture.parent.mkdir(parents=True)
    capture.write_text(json.dumps({"source": "https://www.nfl.com/schedules/2026/by-week/week-12",
                                   "retrieved_utc": iso(STAMP), "as_of": iso(STAMP),
                                   "games": {GID: iso(AS_OF + timedelta(hours=6))}}))
    evidence_path = tmp_path / "research_input.json"
    source = tmp_path / "test-upstream.json"
    source.write_text('{"scope":"synthetic fixture only"}')
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    src = {"source_url": "https://example.test/synthetic", "source_sha256": sha, "available_utc": iso(STAMP)}
    players = []
    teams = {}
    for team, opp in (("AAA", "BBB"), ("BBB", "AAA")):
        ids = {}
        for pos, suffix, avail, rs in (
            ("WR", "001", Availability.ACTIVE_UNKNOWN_WORKLOAD, RosterStatus.ACTIVE),
            ("TE", "002", Availability.UNKNOWN, RosterStatus.ACTIVE),
            ("RB", "003", Availability.IR, RosterStatus.IR),
            ("QB", "004", Availability.ACTIVE_UNKNOWN_WORKLOAD, RosterStatus.ACTIVE),
        ):
            pid = f"{team}{suffix}"
            ids[pos] = pid
            fields = {"position": pos, "team_id": team, "roster_status": rs.value}
            if avail is not Availability.UNKNOWN:
                fields["availability"] = avail.value
            evidence = tuple(Evidence(f"{pid}-{key}", key, value, src["source_url"], "synthetic",
                                      iso(STAMP), iso(STAMP), iso(STAMP), source_sha256=sha)
                             for key, value in fields.items())
            players.append(PersonnelPlayer(pid, team, pos, roster_status=rs, availability=avail, evidence=evidence))
        budgets = [10, 11, 12, 13]
        teams[team] = {
            "defending_team": opp,
            "roster_census": {**src, "team": team, "complete": True, "skill_player_ids": list(ids.values())},
            "role_observations": [{
                "game_id": "PAST", "play_id": "8", "player_id": ids["WR"],
                "event_utc": iso(STAMP - timedelta(days=5)), "available_utc": iso(STAMP),
                "source_kind": "charted_route_participation", "source_id": "test-upstream",
                "source_sha256": sha, "route_observed": True, "alignment": "slot",
                "personnel": "11", "targeted": True, "receiving_yards": 10,
            }],
            "other_target_prior": {**src, "target_weight": 0.4, "covers_unmodeled": [ids["TE"]]},
            "budget": {**src, "game_id": GID, "team": team, "method": "MC", "scenario": "baseline",
                       "stat_basis": "designated_receiver_targets_excludes_non_target_attempts",
                       "team_target_budgets": budgets, "accepted_trial_count": len(budgets),
                       "trial_vector_sha256": hashlib.sha256(json.dumps(budgets, separators=(",", ":")).encode()).hexdigest()},
            "allocation_parameters": {**src, "concentration": 10, "seed": 21},
        }
    doc = {"game_id": GID, "schema": "nfl-breakout-input/1",
           "personnel_snapshot": build_snapshot(players, as_of=STAMP).to_dict(),
           "source_artifacts": {sha: source.name}, "teams": teams}
    args = ["game", "--repo", str(repo), "--game", GID, "--as-of", iso(AS_OF),
            "--out", str(out), "--breakout-input", str(evidence_path)]
    return repo, out, evidence_path, doc, args


def test_opt_in_entrypoint_preserves_forecast_and_refuses_only_incomplete_team(tmp_path, monkeypatch):
    repo, out, evidence_path, doc, args = _fixture(tmp_path)
    monkeypatch.setattr(execute, "now_utc", lambda: AS_OF)

    def unexpected_stack(**kwargs):
        raise AssertionError("opt-in research must not rerun locked forecast")

    monkeypatch.setattr(stack, "run_stack", unexpected_stack)
    packet = repo / "pregame" / "packets" / GID / "packet.json"
    original = packet.read_bytes()
    doc["teams"]["BBB"].pop("budget")
    evidence_path.write_text(json.dumps(doc))
    assert cli.main(args) == 2
    side = out / "breakout_research.json"
    raw = side.read_bytes()
    result = json.loads(raw)
    assert packet.read_bytes() == original and not (out / "packet.json").exists()
    assert result["packet_sha256"] == hashlib.sha256(original).hexdigest()
    assert result["status"] == "RESEARCH_PARTIAL" and result["census_verified"] and len(result["census"]) == 8
    assert result["projection_ready"] is False and result["forecast_changed"] is False
    assert result["team_results"]["AAA"]["target_accounting"] == "verified_per_trial"
    rows = result["team_results"]["AAA"]["breakout_board"]["rows"]
    assert len(rows) == 4
    assert next(r for r in rows if r["player_id"] == "AAA001")["targets"]["expected"] > 0
    assert next(r for r in rows if r["player_id"] == "AAA002")["status"] == "UNAVAILABLE"
    assert result["team_results"]["BBB"]["status"] == "INCOMPLETE"
    assert cli.main(args) == 2 and side.read_bytes() == raw


def test_postkickoff_runner_refuses_before_reading_evidence(tmp_path, monkeypatch):
    _, out, evidence_path, _, args = _fixture(tmp_path)
    monkeypatch.setattr(execute, "now_utc", lambda: AS_OF + timedelta(hours=6))
    assert not evidence_path.exists()
    assert cli.main(args) == 2
    result = json.loads((out / "breakout_research.json").read_text())
    assert result["status"] == "REFUSED" and result["census_verified"] is False
    assert "pregame only" in result["reasons"][0]
    assert "breakout_input_sha256" not in result


def test_unbound_receipt_refuses_census(tmp_path, monkeypatch):
    _, out, evidence_path, doc, args = _fixture(tmp_path)
    monkeypatch.setattr(execute, "now_utc", lambda: AS_OF)
    (tmp_path / "test-upstream.json").write_text("{}")
    evidence_path.write_text(json.dumps(doc))
    assert cli.main(args) == 2
    result = json.loads((out / "breakout_research.json").read_text())
    assert result["status"] == "REFUSED" and result["census_verified"] is False
    assert "source receipt" in result["reasons"][0]


def test_only_receipt_matched_pregame_same_player_quote_is_admitted(tmp_path, monkeypatch):
    _, out, evidence_path, doc, args = _fixture(tmp_path)
    monkeypatch.setattr(execute, "now_utc", lambda: AS_OF)
    q = {"game_id": GID, "player_id": "AAA001", "market": "receiving_yards", "line": 43.5,
         "book": "fixture_book", "price": -110, "observed_utc": iso(STAMP)}
    source = tmp_path / "quotes.json"
    source.write_text(json.dumps({"quotes": [q]}))
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    doc["source_artifacts"][digest] = source.name
    q = {**q, "source_sha256": digest, "source_url": "https://example.test/authorized-quote",
         "available_utc": iso(STAMP)}
    team = doc["teams"]["AAA"]
    team["quotes"] = [q, {**q, "line": 44.5}, {**q, "observed_utc": iso(AS_OF + timedelta(minutes=1))}]
    team["production_priors"] = {"AAA001": {k: team["allocation_parameters"][k] for k in
                                            ("available_utc", "source_url", "source_sha256")} | {
        "catch_probability": .6, "yards_per_catch_mean": 11, "yards_per_catch_sd": 3,
    }}
    evidence_path.write_text(json.dumps(doc))
    assert cli.main(args) == 0
    observation = json.loads((out / "breakout_research.json").read_text())["team_results"]["AAA"]
    assert observation["quote_evidence"]["admitted"] == 1
    assert len(observation["quote_evidence"]["rejected"]) == 2
    board = observation["breakout_board"]["rows"]
    r = next(x for x in board if x["player_id"] == "AAA001")
    assert r["tags"]["alignment"]["route_counts"]["slot"] == 1
    assert r["tags"]["personnel"]["route_counts"]["11"] == 1
    assert r["tags"]["defensive_shell"] is None
    quotes = r["rec_yds"]["market_line_tails"]["lines"]
    assert len(quotes) == 1 and quotes[0]["line"] == 43.5
