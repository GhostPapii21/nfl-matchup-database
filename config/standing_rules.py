"""Single versioned source of truth for Rico's standing NFL rules.

Every script, routine and board should read rules from ``config/standing_rules.json``
through this module instead of hard-coding thresholds (for example the RB carry-share
line, which drifted back to 60% in one Week 16 card after Rico moved it to 50% on
Nov 23, 2026).

    from config.standing_rules import load_standing_rules, rb_carry_share_min
    rules = load_standing_rules()          # validated dict (deep copy)
    rb_carry_share_min()                   # 0.50

The loader fails closed: a malformed or rule-violating file raises
``StandingRulesError`` rather than falling back to defaults. ``projection_ready``
must stay ``false``; this module never changes it.

CLI:  python -m config.standing_rules [--path FILE]   (exit 0 = valid)
"""
from __future__ import annotations

import copy
import json
import math
import re
from pathlib import Path
from typing import Any

DEFAULT_PATH = Path(__file__).resolve().with_name("standing_rules.json")
SUPPORTED_SCHEMA_MAJOR = 1

REQUIRED_KEYS = (
    "schema_version", "rules_version", "updated_at_et", "projection_ready",
    "rb_carry_share_min", "passing_yards", "approved_books", "correlation_rules",
    "weather_rules", "visibility_rules", "pff_rules",
)
KNOWN_BOOKS = ("FanDuel", "DraftKings", "Pinnacle", "BetMGM", "Caesars", "ESPN Bet", "Fanatics")
ALLOWED_WEATHER_SOURCES = ("NWS", "Open-Meteo")
_SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class StandingRulesError(ValueError):
    """Raised when the standing rules file is missing, unreadable or invalid."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("standing rules invalid: " + "; ".join(self.errors))


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_bool(v: Any) -> bool:
    return isinstance(v, bool)


def _section(rules: dict, key: str, errors: list[str]) -> dict | None:
    v = rules.get(key)
    if not isinstance(v, dict):
        errors.append(f"{key} must be an object")
        return None
    return v


def _require_bool(section: dict, path: str, key: str, errors: list[str]) -> None:
    if key not in section:
        errors.append(f"{path}.{key} is required")
    elif not _is_bool(section[key]):
        errors.append(f"{path}.{key} must be true or false")


def _str_list(v: Any) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v)


def validate_standing_rules(rules: Any) -> list[str]:
    """Return a list of validation errors (empty list means valid). Never raises."""
    errors: list[str] = []
    if not isinstance(rules, dict):
        return ["standing rules must be a JSON object"]
    for key in REQUIRED_KEYS:
        if key not in rules:
            errors.append(f"{key} is required")

    sv = rules.get("schema_version")
    m = _SEMVER.match(sv) if isinstance(sv, str) else None
    if not m:
        errors.append("schema_version must be a semantic version string like '1.0.0'")
    elif int(m.group(1)) != SUPPORTED_SCHEMA_MAJOR:
        errors.append(f"schema_version {sv} is not supported (major must be {SUPPORTED_SCHEMA_MAJOR})")

    if "rules_version" in rules and not (isinstance(rules["rules_version"], str) and rules["rules_version"].strip()):
        errors.append("rules_version must be a non-empty string")
    if "updated_at_et" in rules and not (isinstance(rules["updated_at_et"], str) and rules["updated_at_et"].strip()):
        errors.append("updated_at_et must be a non-empty string")

    if "projection_ready" in rules:
        if rules["projection_ready"] is not False:
            errors.append("projection_ready must be false (only the owner may change it, outside this file)")

    if "rb_carry_share_min" in rules:
        v = rules["rb_carry_share_min"]
        if not _is_number(v) or not (0 < v <= 1):
            errors.append("rb_carry_share_min must be a number greater than 0 and at most 1")
    hist = rules.get("rb_carry_share_history")
    if hist is not None:
        if not isinstance(hist, list) or not all(isinstance(h, dict) and _is_number(h.get("value")) for h in hist):
            errors.append("rb_carry_share_history must be a list of objects with a numeric value")

    py = _section(rules, "passing_yards", errors) if "passing_yards" in rules else None
    if py is not None:
        _require_bool(py, "passing_yards", "ban_main_lines", errors)
        _require_bool(py, "passing_yards", "allow_alt_lines", errors)

    if "approved_books" in rules:
        books = rules["approved_books"]
        if not _str_list(books) or not books:
            errors.append("approved_books must be a non-empty list of book names")
        else:
            if len(set(books)) != len(books):
                errors.append("approved_books must not contain duplicates")
            unknown = [b for b in books if b not in KNOWN_BOOKS]
            if unknown:
                errors.append(f"approved_books has unknown books: {unknown}")

    cr = _section(rules, "correlation_rules", errors) if "correlation_rules" in rules else None
    if cr is not None:
        for k in ("forbid_game_total_under_with_same_game_over", "prioritize_same_script_correlation",
                  "limit_unders_per_slip"):
            _require_bool(cr, "correlation_rules", k, errors)
        pod = cr.get("pod_max_player_props_per_game")
        if not isinstance(pod, int) or isinstance(pod, bool) or pod < 1:
            errors.append("correlation_rules.pod_max_player_props_per_game must be a positive integer")

    wr = _section(rules, "weather_rules", errors) if "weather_rules" in rules else None
    if wr is not None:
        allowed = wr.get("allowed_sources")
        forbidden = wr.get("forbidden_sources")
        if not _str_list(allowed) or not allowed:
            errors.append("weather_rules.allowed_sources must be a non-empty list")
        else:
            bad = [s for s in allowed if s not in ALLOWED_WEATHER_SOURCES]
            if bad:
                errors.append(f"weather_rules.allowed_sources may only contain {list(ALLOWED_WEATHER_SOURCES)}; got {bad}")
        if not _str_list(forbidden):
            errors.append("weather_rules.forbidden_sources must be a list")
        elif "PFF" not in forbidden:
            errors.append("weather_rules.forbidden_sources must include PFF")
        if _str_list(allowed) and _str_list(forbidden):
            both = sorted(set(allowed) & set(forbidden))
            if both:
                errors.append(f"weather sources cannot be both allowed and forbidden: {both}")
        for k in ("judge_by_hourly_precip_intensity_and_wind", "flag_only_keep_players_visible"):
            _require_bool(wr, "weather_rules", k, errors)
        for k in ("wind_sustained_flag_mph", "wind_gust_flag_mph"):
            v = wr.get(k)
            if not _is_number(v) or v <= 0:
                errors.append(f"weather_rules.{k} must be a positive number")

    vis = _section(rules, "visibility_rules", errors) if "visibility_rules" in rules else None
    if vis is not None:
        _require_bool(vis, "visibility_rules", "keep_discussed_and_cut_players_visible", errors)

    pff = _section(rules, "pff_rules", errors) if "pff_rules" in rules else None
    if pff is not None:
        for k in ("matchups_only_never_weather", "require_second_public_source", "ignore_pff_edge_pct"):
            _require_bool(pff, "pff_rules", k, errors)
    return errors


def load_standing_rules(path: str | Path | None = None) -> dict:
    """Load and validate the standing rules. Raises StandingRulesError on any problem."""
    p = Path(path) if path is not None else DEFAULT_PATH
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise StandingRulesError([f"standing rules file not found: {p}"]) from None
    except (OSError, json.JSONDecodeError) as exc:
        raise StandingRulesError([f"standing rules file unreadable: {p}: {exc}"]) from None
    errors = validate_standing_rules(raw)
    if errors:
        raise StandingRulesError(errors)
    return copy.deepcopy(raw)


# ------------------------------------------------------------------ accessors
def rb_carry_share_min(rules: dict | None = None) -> float:
    return float((rules or load_standing_rules())["rb_carry_share_min"])


def rb_carry_share_ok(share: float, rules: dict | None = None) -> bool:
    """True when an RB's carry share clears the do-not-play line (share >= minimum)."""
    if not _is_number(share):
        raise ValueError("carry share must be a finite number")
    return share >= rb_carry_share_min(rules) - 1e-12


def approved_books(rules: dict | None = None) -> tuple[str, ...]:
    return tuple((rules or load_standing_rules())["approved_books"])


def passing_yards_allowed(line_type: str, rules: dict | None = None) -> bool:
    """line_type: 'main' or 'alt'."""
    py = (rules or load_standing_rules())["passing_yards"]
    if line_type == "main":
        return not py["ban_main_lines"]
    if line_type == "alt":
        return bool(py["allow_alt_lines"])
    raise ValueError("line_type must be 'main' or 'alt'")


def weather_source_allowed(source: str, rules: dict | None = None) -> bool:
    wr = (rules or load_standing_rules())["weather_rules"]
    return source in wr["allowed_sources"] and source not in wr["forbidden_sources"]


def correlation_rules(rules: dict | None = None) -> dict:
    return dict((rules or load_standing_rules())["correlation_rules"])


def projection_ready(rules: dict | None = None) -> bool:
    return (rules or load_standing_rules())["projection_ready"] is True


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Validate the standing NFL rules config.")
    ap.add_argument("--path", default=None)
    a = ap.parse_args(argv)
    try:
        rules = load_standing_rules(a.path)
    except StandingRulesError as exc:
        print(f"INVALID: {exc}")
        return 1
    print(f"OK schema {rules['schema_version']} rules {rules['rules_version']} "
          f"rb_carry_share_min={rules['rb_carry_share_min']} projection_ready={rules['projection_ready']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
