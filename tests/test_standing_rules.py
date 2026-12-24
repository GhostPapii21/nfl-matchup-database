"""Standing NFL rules config: one validated source of truth for Rico's rules."""
import copy
import json

import pytest

from config import standing_rules as SR


def base():
    return json.loads(SR.DEFAULT_PATH.read_text(encoding="utf-8"))


def write(tmp_path, rules):
    p = tmp_path / "standing_rules.json"
    p.write_text(json.dumps(rules), encoding="utf-8")
    return p


def test_default_file_loads_and_validates():
    rules = SR.load_standing_rules()
    assert SR.validate_standing_rules(rules) == []


def test_defaults_match_rico_standing_rules():
    r = SR.load_standing_rules()
    assert r["schema_version"] == "1.0.0"
    assert r["projection_ready"] is False
    assert r["rb_carry_share_min"] == 0.50
    assert any(h.get("value") == 0.60 for h in r["rb_carry_share_history"])
    assert r["passing_yards"]["ban_main_lines"] is True
    assert r["passing_yards"]["allow_alt_lines"] is True
    assert r["approved_books"] == ["FanDuel", "DraftKings", "Pinnacle", "BetMGM"]
    c = r["correlation_rules"]
    assert c["forbid_game_total_under_with_same_game_over"] is True
    assert c["prioritize_same_script_correlation"] is True
    assert c["limit_unders_per_slip"] is True
    assert c["pod_max_player_props_per_game"] == 2
    w = r["weather_rules"]
    assert w["allowed_sources"] == ["NWS", "Open-Meteo"]
    assert "PFF" in w["forbidden_sources"]
    assert w["judge_by_hourly_precip_intensity_and_wind"] is True
    assert w["flag_only_keep_players_visible"] is True
    assert w["wind_sustained_flag_mph"] == 15 and w["wind_gust_flag_mph"] == 20
    assert r["visibility_rules"]["keep_discussed_and_cut_players_visible"] is True
    assert all(r["pff_rules"][k] is True for k in (
        "matchups_only_never_weather", "require_second_public_source", "ignore_pff_edge_pct"))


def test_accessors_and_rb_50_percent_line():
    assert SR.rb_carry_share_min() == 0.50
    # Week 16 examples: 53% clears the 50% line, 49% does not; the old 60% line is not applied.
    assert SR.rb_carry_share_ok(0.53) and SR.rb_carry_share_ok(0.50)
    assert not SR.rb_carry_share_ok(0.49)
    assert SR.approved_books() == ("FanDuel", "DraftKings", "Pinnacle", "BetMGM")
    assert SR.passing_yards_allowed("main") is False
    assert SR.passing_yards_allowed("alt") is True
    with pytest.raises(ValueError):
        SR.passing_yards_allowed("teaser")
    assert SR.weather_source_allowed("NWS") and SR.weather_source_allowed("Open-Meteo")
    assert not SR.weather_source_allowed("PFF")
    assert SR.correlation_rules()["pod_max_player_props_per_game"] == 2
    assert SR.projection_ready() is False


def test_loaded_rules_are_a_copy():
    a = SR.load_standing_rules()
    a["approved_books"].clear()
    assert SR.load_standing_rules()["approved_books"]


def mutate(fn):
    r = base()
    fn(r)
    return r


INVALID = {
    "carry_share_above_one": (lambda r: r.update(rb_carry_share_min=1.5), "rb_carry_share_min"),
    "carry_share_zero": (lambda r: r.update(rb_carry_share_min=0), "rb_carry_share_min"),
    "carry_share_percent_not_fraction": (lambda r: r.update(rb_carry_share_min=50), "rb_carry_share_min"),
    "carry_share_string": (lambda r: r.update(rb_carry_share_min="0.5"), "rb_carry_share_min"),
    "carry_share_bool": (lambda r: r.update(rb_carry_share_min=True), "rb_carry_share_min"),
    "pff_weather_allowed": (lambda r: r["weather_rules"].update(allowed_sources=["NWS", "PFF"]), "allowed_sources"),
    "pff_not_forbidden": (lambda r: r["weather_rules"].update(forbidden_sources=[]), "PFF"),
    "empty_books": (lambda r: r.update(approved_books=[]), "approved_books"),
    "unknown_book": (lambda r: r.update(approved_books=["FanDuel", "SomeBook"]), "unknown books"),
    "duplicate_books": (lambda r: r.update(approved_books=["FanDuel", "FanDuel"]), "duplicates"),
    "projection_ready_true": (lambda r: r.update(projection_ready=True), "projection_ready"),
    "projection_ready_string": (lambda r: r.update(projection_ready="false"), "projection_ready"),
    "bad_schema": (lambda r: r.update(schema_version="v1"), "schema_version"),
    "unsupported_schema_major": (lambda r: r.update(schema_version="2.0.0"), "not supported"),
    "missing_key": (lambda r: r.pop("pff_rules"), "pff_rules is required"),
    "passing_yards_not_bool": (lambda r: r["passing_yards"].update(allow_alt_lines="yes"), "allow_alt_lines"),
    "pod_zero": (lambda r: r["correlation_rules"].update(pod_max_player_props_per_game=0), "pod_max"),
    "wind_negative": (lambda r: r["weather_rules"].update(wind_gust_flag_mph=-1), "wind_gust_flag_mph"),
    "correlation_not_object": (lambda r: r.update(correlation_rules=[]), "correlation_rules must be an object"),
}


@pytest.mark.parametrize("name", sorted(INVALID))
def test_invalid_values_are_rejected(name, tmp_path):
    fn, needle = INVALID[name]
    rules = mutate(fn)
    errors = SR.validate_standing_rules(rules)
    assert errors and any(needle in e for e in errors), errors
    with pytest.raises(SR.StandingRulesError):
        SR.load_standing_rules(write(tmp_path, rules))


def test_missing_or_broken_file_fails_closed(tmp_path):
    with pytest.raises(SR.StandingRulesError):
        SR.load_standing_rules(tmp_path / "nope.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(SR.StandingRulesError):
        SR.load_standing_rules(bad)
    assert SR.validate_standing_rules([]) == ["standing rules must be a JSON object"]


def test_cli_exit_codes(tmp_path, capsys):
    assert SR.main([]) == 0
    r = mutate(lambda r: r.update(approved_books=[]))
    assert SR.main(["--path", str(write(tmp_path, r))]) == 1
    assert "INVALID" in capsys.readouterr().out


def test_valid_alternative_owner_choices_pass(tmp_path):
    # Rico may later ban all passing yards or change the books list; both stay valid configs.
    r = base()
    r["passing_yards"]["allow_alt_lines"] = False
    r["approved_books"] = ["FanDuel", "DraftKings"]
    assert SR.validate_standing_rules(copy.deepcopy(r)) == []
    assert SR.passing_yards_allowed("alt", SR.load_standing_rules(write(tmp_path, r))) is False
