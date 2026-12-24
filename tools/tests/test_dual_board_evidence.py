"""Free evidence: causal maps, honest gaps, two-stage certificate, independent check."""
import ast
import copy
import gzip
import json
import tempfile
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tools import dual_board_certify as C
from tools import dual_board_evidence as E
from tools import dual_board_evidence_inputs as I
from tools import dual_board_evidence_verify as V
from tools import dual_board_gate as G
from tools.dual_board_data import build_payload

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ROOT / "research/dual_boards/evidence/2026_week16/inputs"
SUMMARY = json.loads((INPUTS.parent / "summary.json").read_bytes())
CUT = SUMMARY["cutoff_utc"]
GID = "2026_16_HOU_PHI"
# The live board is rebuilt often, so the tests use the exact copy that was certified.
BOARD = Path(tempfile.mkdtemp()) / f"{GID}.json"
BOARD.write_bytes(gzip.decompress((ROOT / f"fixtures/free_evidence/{GID}.board.json.gz").read_bytes()))
KICK = E.utc("2026-12-25T01:15:00Z")


@pytest.fixture(scope="module")
def bundle():
    return E.build_bundle(ROOT, BOARD, CUT, INPUTS)


def reseal(b):
    b["content_sha256"] = E.digest(E.canonical({k: v for k, v in b.items() if k != "content_sha256"}))
    return b


def check(b, **kw):
    return V.verify(ROOT, BOARD, b, CUT, INPUTS, **kw)


# ---- maps

def play(**kw):
    base = dict(game_id="2026_01_A_B", play_id=1, season=2026, week=1, start_time="9/13/26, 13:00:00", posteam="A", defteam="B",
                pass_attempt=1, rush_attempt=0, sack=0, two_point_attempt=0, pass_location="left", air_yards=5.0, run_location=None,
                run_gap=None, passer_player_id="00-0000001", complete_pass=1, passing_yards=7.0, rushing_yards=np.nan, pass_touchdown=0,
                rush_touchdown=0, interception=0, epa=.1)
    return base | kw


@pytest.mark.parametrize("side,air,zone", [("left", -.1, "L0"), ("left", 0, "L1"), ("middle", 9.9, "M1"), ("right", 10, "R2"),
                                           ("middle", 19.9, "M2"), ("right", 20, "R3"), (None, 5, "UNK"), ("left", np.nan, "UNK")])
def test_pass_zone_edges_agree_with_independent_check(side, air, zone):
    p, _ = E.attempts(pd.DataFrame([play(pass_location=side, air_yards=air)]))
    assert p.cell.iloc[0] == zone == V.pass_bin(side, air)


@pytest.mark.parametrize("side,gap,lane", [("middle", None, "M"), ("left", "end", "L_end"), ("right", "guard", "R_guard"),
                                           ("left", None, "UNK"), (None, None, "UNK")])
def test_middle_is_a_lane_and_missing_gap_is_unknown(side, gap, lane):
    _, r = E.attempts(pd.DataFrame([play(pass_attempt=0, rush_attempt=1, run_location=side, run_gap=gap, rushing_yards=3.)]))
    assert r.cell.iloc[0] == lane == V.rush_bin(side, gap)


def test_sacks_and_two_point_tries_are_not_attempts():
    p, _ = E.attempts(pd.DataFrame([play(), play(sack=1), play(two_point_attempt=1)]))
    assert len(p) == 1


def test_future_plays_never_reach_the_maps():
    past = pd.DataFrame([play(play_id=i) for i in range(3)])
    future = pd.DataFrame([play(week=16, start_time="12/24/26, 20:15:00", game_id=GID, air_yards=50.),
                           play(week=15, start_time="12/25/26, 13:00:00", game_id="2026_15_C_D"), play(week=17, start_time="1/3/27, 13:00:00"),
                           play(season=2025, week=3)])
    clean, dropped0 = E.causal_plays(past, 2026, 16, KICK, GID)
    dirty, dropped = E.causal_plays(pd.concat([past, future]), 2026, 16, KICK, GID)
    assert dropped0 == 0 and dropped == 4
    assert E.pass_cells(E.attempts(clean)[0]) == E.pass_cells(E.attempts(dirty)[0])


def test_snapshot_pulled_after_cutoff_is_not_used():
    with pytest.raises(ValueError, match="NO_SNAPSHOT_BEFORE_CUTOFF"):
        E.pick_snapshot(ROOT, "pbp_2026_w1_*_pulled_*", 16, E.utc("2026-12-22T00:00:00Z"))


def test_partial_week_snapshot_is_refused():
    """The Nov 30 pull says week 12 is present, but two games had not been added yet."""
    d = pd.read_parquet(ROOT / E.NFLVERSE / "pbp_2026_w1_12_pulled_20261130T0230Z.parquet", columns=["game_id", "week"])
    m = pd.read_csv(ROOT / E.GAMEBOOKS / "MANIFEST_ALL.csv")
    assert 12 in set(d.week) and set(m[m.week.le(12)].gid) - set(d.game_id)


def test_backup_with_no_history_gets_the_league_mean_and_widest_range():
    cal = json.loads(E.CALIBRATION.read_bytes())
    lg = {"keys": E.ZONES[:-1], "share": np.full(12, 1 / 12), "mean": np.full(12, 7.), "var": np.full(12, 90.), "per_game": 32.}
    def width(n):
        w = cal["widening"]["pass"][E.bucket(n * 12)]
        return E.estimate(np.full(12, n), np.full(12, 7. * n), lg, cal["shrink"]["qb_pass"], cal["shrink"]["pass_efficiency"], w)
    empty, some, lots = width(0), width(8), width(40)
    assert np.allclose(empty["share"], 1 / 12) and np.allclose(empty["eff"], 7)
    for k in ("wide_share", "wide_eff"):
        assert (empty[k] > some[k]).all() and (some[k] > lots[k]).all()
    assert (empty["wide_share"] >= empty["half_share"]).all()


def test_calibration_never_narrows_a_range():
    w = json.loads(E.CALIBRATION.read_bytes())["widening"]
    assert all(v >= 1 for k in w.values() for b in k.values() for v in b.values())


# ---- real bundle and the independent verifier

def test_real_bundle_passes_and_is_deterministic(bundle):
    assert check(bundle)["failures"] == []
    assert E.build_bundle(ROOT, BOARD, CUT, INPUTS) == bundle
    assert bundle["official_totals"]["status"] == "RECONCILED" and bundle["causality"]["max_source_week"] == 15


def test_verifier_shares_no_code_with_the_producer():
    tree = ast.parse(Path(V.__file__).read_text())
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not [n for n in names if n and (n.startswith(("engines", "tools")) or "evidence" in n)]


@pytest.mark.parametrize("name,edit,expect", [
    ("count", lambda b: b["teams"]["PHI"]["maps"]["defense_pass"]["cells"]["M2"].update(attempts=999), "maps_recomputed"),
    ("lane", lambda b: b["teams"]["HOU"]["maps"]["offense_rush"]["cells"]["M"].update(yards=0), "maps_recomputed"),
    ("charting", lambda b: b["teams"]["HOU"]["maps"]["defense_pass"]["cells"]["L1"].update(blitzed=0), "maps_recomputed"),
    ("routes", lambda b: b["teams"]["PHI"]["maps"]["rushers"].update(x={"routes": 25, "cells": {}}), "no_fabricated_fields"),
    ("pressure", lambda b: b["teams"]["PHI"]["quarterback"].update(pressure_rate=.31), "no_fabricated_fields"),
    ("filled gap", lambda b: b["free_data_gaps"]["routes_run"].update(status="OK", value=30), "gaps_marked_unavailable"),
    ("dropped gap", lambda b: b["free_data_gaps"].pop("play_level_pressure"), "gaps_marked_unavailable"),
    ("narrow range", lambda b: b["teams"]["PHI"]["maps"]["defense_pass"]["cells"]["M2"]["estimate"].update(share_widened_half_width=.0001), "ranges"),
    ("promotion", lambda b: b.update(projection_ready=True), "research_only"),
    ("wrong passer", lambda b: b["teams"]["PHI"]["quarterback"].update(player_id="00-0039398"), "quarterback_receipts"),
    ("invented report", lambda b: b["teams"]["PHI"]["injury_report"].update(status="NOT_YET_PUBLISHED"), "injury_receipts"),
])
def test_tampering_is_caught_even_when_resealed(bundle, name, edit, expect):
    b = copy.deepcopy(bundle)
    edit(b)
    assert any(f.startswith(expect) for f in check(reseal(b))["failures"]), name


def test_changed_source_hash_and_post_kickoff_cutoff_fail(bundle):
    b = copy.deepcopy(bundle)
    b["sources"]["pbp"]["sha256"] = "0" * 64
    assert not check(reseal(b))["ok"]
    with pytest.raises(ValueError, match="POST_KICKOFF"):
        E.build_bundle(ROOT, BOARD, KICK.isoformat(), INPUTS)


# ---- receipts

def roster(ids=(("00-0000001", "Sam One"), ("00-0000002", "Tom Two")), status="ACT"):
    return pd.DataFrame([dict(team="PHI", gsis_id=i, full_name=n, position="QB", status=status, last_name=n.split()[-1]) for i, n in ids])


def qb(listed="Sam One", chart="00-0000001", news=(), inj=(), **kw):
    b = {"game": {"game_id": GID, "listed_qbs": {"PHI": listed}}, "sides": {"x": {"offense": "PHI", "offense_injuries": kw.get("espn", [])}}}
    d = pd.DataFrame([dict(team="PHI", pos_abb="QB", pos_rank=1, gsis_id=chart)])
    return E.qb_receipt("PHI", b, kw.get("roster", roster()), d, {"players": list(inj)}, {"announcements": list(news)}, KICK, E.utc(CUT))


def news(player="Tom Two", pid="00-0000002", **kw):
    return dict(game_id=GID, team="PHI", player_id=pid, player=player, url="https://www.philadelphiaeagles.com/news/x", publisher="x",
                published_utc="2026-12-22T22:00:00Z", observed_utc="2026-12-23T20:00:00Z", html_sha256="0" * 64,
                quote=f"{player} will start on Thursday, the coach said.") | kw


def test_quarterback_needs_two_sources_or_the_club():
    assert qb()["status"] == "expected_corroborated"
    assert qb(chart="00-0000002")["status"] == "conflict"
    r = qb(chart="00-0000002", news=[news()])
    assert (r["status"], r["player_id"]) == ("officially_announced", "00-0000002")
    assert qb(news=[news(), news("Sam One", "00-0000001")])["status"] == "conflict"


@pytest.mark.parametrize("bad", [dict(url="https://www.sportingnews.com/x"), dict(url="http://www.philadelphiaeagles.com/x"),
                                 dict(observed_utc="2026-12-24T20:00:00Z"), dict(published_utc="2026-12-01T00:00:00Z"),
                                 dict(quote="Tom Two will not be the starting quarterback."), dict(quote="Tom Two practiced."), dict(player_id="00-0000009")])
def test_weak_announcements_do_not_settle_a_conflict(bad):
    assert qb(chart="00-0000002", news=[news(**bad)])["status"] == "conflict"


def test_conditional_announcement_needs_a_second_source():
    q = "Tom Two will start. Absent that, Sam One is ready."
    assert qb(chart="00-0000002", news=[news(quote=q)])["conditional_announcement"]
    assert qb(news=[news(quote=q)])["status"] == "conflict"


def test_unavailable_quarterback_blocks():
    assert qb(roster=roster(status="DEV"))["status"] == "conflict"
    assert qb(inj=[dict(player="Sam One", practice=None, game_status="Out")])["status"] == "conflict"
    assert qb(espn=[dict(player="Sam One", espn="Doubtful")])["status"] == "conflict"


def test_injury_report_for_another_week_is_not_carried_forward():
    old = pd.DataFrame([dict(season=2026, week=15, team="PHI", full_name="Sam One", gsis_id="1", position="QB", practice_status="x", report_status="Out")])
    assert E.injury_receipt("PHI", 16, 2026, old, None)["status"] == "NOT_YET_PUBLISHED"
    empty = {"season": 2026, "week": 16, "teams": {}}
    assert E.injury_receipt("PHI", 16, 2026, None, empty)["status"] == "NOT_YET_PUBLISHED"


def test_postgame_inactive_flag_on_roster_is_refused(monkeypatch):
    b = json.loads(BOARD.read_bytes())
    real = E._parquet
    def flagged(path, sha):
        d = real(path, sha).copy()
        d.loc[d.week.eq(16) & d.team.eq("PHI"), "status"] = "INA"
        return d
    monkeypatch.setattr(E, "_parquet", flagged)
    with pytest.raises(ValueError, match="POSTGAME_ROSTER_FLAGS"):
        E.roster_receipt(ROOT, b, 2026, 16, E.utc(CUT))


# ---- stages

def decided(b, failures=(), inactives=None):
    return C.decide(b, {"failures": list(failures), "inactives_failures": inactives})


def test_stage_rules(bundle):
    assert decided(bundle)[0] == "PROVISIONAL" and decided(bundle)[2] == ["OFFICIAL_INACTIVES_NOT_AVAILABLE_YET"]
    assert decided(bundle, inactives=[])[0] == "FINAL"
    assert decided(bundle, inactives=["INACTIVES_CLOCK"])[0] == "PROVISIONAL"
    assert decided(bundle, failures=["x"], inactives=[])[0] == "BLOCKED"
    for edit in (lambda b: b["teams"]["PHI"]["injury_report"].update(status="NOT_YET_PUBLISHED"),
                 lambda b: b["teams"]["PHI"]["quarterback"].update(status="conflict"),
                 lambda b: b["depth_chart"].update(status="MISSING_OR_STALE")):
        b = copy.deepcopy(bundle)
        edit(b)
        assert decided(b, inactives=[])[0] == "BLOCKED"


def club_list(tmp_path, r, change=lambda d: None):
    """Synthetic club lists, used only to exercise the FINAL path. Never written to the repo."""
    from phase15.official_inactives import CLUB_SITES
    pub = KICK - timedelta(minutes=88)
    def side(t):
        names = r[(r.team == t) & r.position.isin(["OL", "DL", "T", "G", "DE", "DT"])].full_name.head(5)
        return dict(team=t, status="OK", url=CLUB_SITES[t][1] + "/news/inactives-week-16", published_utc=pub.isoformat(),
                    parser="club INACTIVES heading list", players=[{"name": n, "as_printed": n} for n in names])
    teams = {t: side(t) for t in ("HOU", "PHI")}
    d = dict(schema="official-inactives/1", game_id=GID, kickoff_utc=KICK.isoformat(), retrieved_utc=(KICK - timedelta(minutes=80)).isoformat(),
             status="OK", teams=teams, inactives={t: [p["name"] for p in v["players"]] for t, v in teams.items()})
    change(d)
    f = tmp_path / "inactives.json"
    f.write_text(json.dumps(d))
    return f


def test_final_path_and_every_way_it_should_fail(tmp_path):
    r, _ = E.roster_receipt(ROOT, json.loads(BOARD.read_bytes()), 2026, 16, E.utc(CUT))
    at, starters = KICK - timedelta(minutes=70), {"HOU": "C.J. Stroud", "PHI": "Tanner McKee"}
    run = lambda change=lambda d: None, when=at: V.check_inactives(club_list(tmp_path, r, change), GID, ("HOU", "PHI"), KICK, when, r, starters)
    assert run() == []
    phi = lambda d: d["teams"]["PHI"]
    assert "INACTIVES_CLOCK" in run(when=KICK + timedelta(minutes=1))
    assert "INACTIVES_CLOCK" in run(when=KICK - timedelta(minutes=100))
    assert "INACTIVES_NOT_A_PRINTED_LIST:PHI" in run(lambda d: phi(d).update(parser="sentences naming inactive players"))
    assert "STARTING_QB_LISTED_INACTIVE:PHI" in run(lambda d: phi(d)["players"].append({"name": "Tanner McKee"}))
    assert any(x.startswith("INACTIVE_NOT_ON_ROSTER") for x in run(lambda d: phi(d)["players"].append({"name": "Nobody Real"})))
    assert "INACTIVES_RECORD_INVALID" in run(lambda d: phi(d).update(url="https://www.espn.com/news/inactives"))


def test_real_devito_file_is_rejected():
    f = ROOT / "phase15/inactives/2026_15_NE_KC/inactives_20261222T000234Z.json"
    d = json.loads(f.read_bytes())
    r = pd.read_parquet(sorted((ROOT / E.NFLVERSE).glob("roster_weekly_2026_pulled_*.parquet"))[-1])
    bad = V.check_inactives(f, "2026_15_NE_KC", ("NE", "KC"), E.utc(d["kickoff_utc"]), E.utc(d["retrieved_utc"]), r[r.week.eq(15)], {"NE": "Tommy DeVito"})
    assert "INACTIVES_CONTRADICTION:NE:Tommy DeVito" in bad and "STARTING_QB_LISTED_INACTIVE:NE" in bad


def test_later_inactives_file_is_ignored(tmp_path):
    (tmp_path / GID).mkdir()
    f = tmp_path / GID / "inactives_x.json"
    f.write_text(json.dumps({"retrieved_utc": "2026-12-25T00:00:00Z"}))
    assert C.newest_inactives(tmp_path, GID, E.utc(CUT)) is None
    assert C.newest_inactives(tmp_path, GID, KICK) == f


# ---- the strict gate does not move

def test_certificate_changes_no_strict_gate_result(tmp_path, bundle):
    _, cert = C.certify_game(ROOT, BOARD, CUT, INPUTS)
    d = tmp_path / "ev" / GID
    d.mkdir(parents=True)
    (d / "certificate.json").write_text(json.dumps(cert))
    (d / "bundle.json.gz").write_bytes(gzip.compress(E.canonical(bundle), mtime=0))
    plain, marked = build_payload(BOARD, CUT), build_payload(BOARD, CUT, evidence_dir=tmp_path / "ev")
    assert "free_evidence" not in plain and marked.pop("free_evidence")["stage"] == "PROVISIONAL"
    assert plain == marked
    out = [G.prepare({"game_id": GID, "path": str(BOARD)}, tmp_path / str(i), as_of=CUT, review_kwargs=k)
           for i, k in enumerate((None, {"evidence_dir": tmp_path / "ev"}))]
    flags = ("data_complete", "research_complete", "simulation_ready", "production_certified", "renderer_ready", "issues")
    assert [out[0][k] for k in flags] == [out[1][k] for k in flags] and out[1]["data_complete"] is False
    assert "free_evidence_certification" not in out[0] and out[1]["free_evidence_certification"]["stage"] == "PROVISIONAL"


def test_expired_or_edited_certificate_is_not_honoured(tmp_path, bundle):
    _, cert = C.certify_game(ROOT, BOARD, CUT, INPUTS)
    d = tmp_path / GID
    d.mkdir()
    (d / "bundle.json.gz").write_bytes(gzip.compress(E.canonical(bundle)))
    ask = lambda at: C.load_certificate(tmp_path, game_id=GID, board_sha256=cert["board_sha256"], at=at)
    (d / "certificate.json").write_text(json.dumps(cert))
    assert ask(E.utc(CUT))["stage"] == "PROVISIONAL"
    for at, edit in ((E.utc(CUT) + timedelta(hours=25), {}), (E.utc(CUT), {"bundle_sha256": "0"}), (E.utc(CUT), {"stage": "BLOCKED"})):
        (d / "certificate.json").write_text(json.dumps(cert | edit))
        with pytest.raises(ValueError):
            ask(at)
    assert build_payload(BOARD, CUT, evidence_dir=tmp_path)["free_evidence"]["stage"] == "NOT_CERTIFIED"


def test_committed_summary_matches_certificates_and_claims_no_final():
    certs = [json.loads(p.read_bytes()) for p in (INPUTS.parent / "games").glob("*/certificate.json")]
    n = {s: sum(c["stage"] == s for c in certs) for s in ("PROVISIONAL", "FINAL", "BLOCKED")}
    assert SUMMARY["certificates"] == {"provisional": n["PROVISIONAL"], "final": n["FINAL"], "blocked": n["BLOCKED"], "games": 16}
    assert n["FINAL"] == 0 and all(c["projection_ready"] is False for c in certs)


# ---- input parsing

def page(rows, team="Eagles"):
    return ('<a href="/injuries/league/2026/reg16">x</a><div class="d3-o-section-sub-title"><span>' + team + "</span></div><table><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>")


def test_injury_page_parser():
    got = I.parse_nfl_injuries(page([("<a> Henry To&#x27;oTo&#x27;o </a>", "LB", "Knee", "Did Not Participate In Practice", "Out")]), 2026, 16)
    assert got["PHI"][0] == dict(player="Henry To'oTo'o", position="LB", injury="Knee", practice_status="Did Not Participate In Practice", game_status="Out")
    assert I.parse_nfl_injuries(page([]), 2026, 16) == {}
    with pytest.raises(ValueError):
        I.parse_nfl_injuries(page([]), 2026, 15)
    with pytest.raises(ValueError):
        I.parse_nfl_injuries(page([], "Sharks"), 2026, 16)


def test_failed_pull_removes_the_old_file(tmp_path):
    (tmp_path / "injuries_nfl_com.json").write_text("stale")
    def down(url):
        raise OSError("down")
    log = I.collect(2026, 16, tmp_path, fetcher=down)
    assert not (tmp_path / "injuries_nfl_com.json").exists() and sum("FAILED" in x[1] for x in log) == 3
