"""Research-only breakout rows. The census is the roster boundary, not a volume filter."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path

import numpy as np

from engines.exact_market import count_at

THRESHOLDS = (60, 80, 100)
MARKET = {"targets": "targets", "receiving_yards": "rec_yds", "rec_yds": "rec_yds",
          "rushing_yards": "rush_yds", "rush_yds": "rush_yds",
          "rush_rec_yards": "rush_rec_yds", "rush_rec_yds": "rush_rec_yds"}
YARDS = ("rec_yds", "rush_yds", "rush_rec_yds")
TAG_FIELDS = ("defensive_shell", "alignment", "personnel", "scheme")


def _identity(r):
    game, player = r.get("game_id"), r.get("player_id")
    if not isinstance(game, str) or not game or not isinstance(player, str) or not player:
        raise ValueError("rows must carry game_id and stable player_id")
    return game, player


def _metric(r):
    return MARKET.get(r.get("metric") or r.get("market"))


def _float(x):
    if isinstance(x, bool):
        return None
    try:
        f = float(x)
        return f if np.isfinite(f) else None
    except (ValueError, TypeError, OverflowError):
        return None


def _draws(r):
    if r is None or r.get("draws") is None:
        return None
    try:
        a = np.asarray(r["draws"], dtype=np.float64)
    except (ValueError, TypeError, OverflowError):
        return None
    return a if a.ndim == 1 and a.size and np.isfinite(a).all() else None


def _tail(r, line, draws):
    if r is None:
        return None
    if draws is not None:
        return {"probability": float((draws >= float(line)).mean()), "n": len(draws),
                "basis": "SAME_SERIES_EMPIRICAL_DRAWS"}
    if (h := r.get("exact_market_counts")) is not None:
        try:
            counts = count_at(h, line)
        except (ValueError, TypeError):
            return None
        return {"probability": (counts["over"] + counts["push"]) / counts["n"],
                "n": counts["n"], "basis": "NATIVE_COUNT_GRID"}
    return None


def _stamp(x):
    if not isinstance(x, str):
        return None
    try:
        t = datetime.fromisoformat(x.replace("Z", "+00:00"))
        return t if t.tzinfo is not None else None
    except ValueError:
        return None


def _observed(q, cutoff):
    source = q.get("source") or q.get("source_url")
    stamp = q.get("observed_utc") or q.get("source_observed_utc") or q.get("retrieved_utc")
    t = _stamp(stamp)
    if not isinstance(source, str) or not source or t is None or cutoff is None or t > cutoff:
        return None
    if not isinstance(q.get("book"), str) or not q["book"] or isinstance(q.get("line"), bool):
        return None
    try:
        line = Decimal(str(q["line"]))
        if not line.is_finite() or not 0 <= line <= 2**40:
            return None
    except (InvalidOperation, KeyError):
        return None
    return source, stamp, line


def _market_tail(r, quotes, cutoff, draws):
    lines = []
    for q in quotes:
        match = _observed(q, cutoff)
        if match is None:
            continue
        source, stamp, line = match
        lines.append({"book": q["book"], "line": float(line), "source": source, "observed_utc": stamp,
                      "over_market_line_by": [
                          {"yards": delta, "threshold_at_least": float(line + delta),
                           "exact_tail": _tail(r, line + delta, draws)} for delta in (20, 30)]})
    lines.sort(key=lambda q: (q["book"], q["line"], q["observed_utc"]))
    return {"status": ("OBSERVED_NOT_SETTLEMENT_VERIFIED" if lines else
                       "UNKNOWN_NO_CUTOFF" if cutoff is None else "UNKNOWN_NO_MATCHED_OBSERVED_LINE"),
            "lines": lines}


def _aligned(r, control, a, b):
    if a is None or b is None:
        return "UNAVAILABLE_NO_PAIRED_DRAWS"
    sample_id = r.get("paired_sample_id")
    if not isinstance(sample_id, str) or not sample_id or sample_id != control.get("paired_sample_id"):
        return "UNAVAILABLE_TRIAL_ALIGNMENT"
    ids, controls = r.get("trial_ids"), control.get("trial_ids")
    if not isinstance(ids, (list, tuple, range)) or not isinstance(controls, (list, tuple, range)) or len(ids) != len(a) or len(b) != len(a):
        return "UNAVAILABLE_TRIAL_ALIGNMENT"
    if not all(type(x) in (str, int) and x != "" for x in ids) or len(set(ids)) != len(ids):
        return "UNAVAILABLE_TRIAL_ALIGNMENT"
    if tuple(ids) != tuple(controls) or any(type(x) is not type(y) for x, y in zip(ids, controls)):
        return "UNAVAILABLE_TRIAL_ALIGNMENT"
    return "EXACT_ALIGNED_NATIVE_DRAWS"


def _paired(r, primary, a):
    """Compare only aligned raw outcomes with the same ordered unique trial IDs."""
    b = _draws(primary)
    status = _aligned(r, primary, a, b)
    if status != "EXACT_ALIGNED_NATIVE_DRAWS":
        return {"status": status}
    pairs = {}
    for line in THRESHOLDS:
        hit, base = a >= line, b >= line
        gain, loss = int((hit & ~base).sum()), int((~hit & base).sum())
        pairs[str(line)] = {"additional_hits": gain, "lost_hits": loss, "n": len(a),
                            "delta_probability": (gain - loss) / len(a),
                            "status": "PRIMARY_LOWER" if gain > loss else
                                      "PRIMARY_HIGHER" if gain < loss else "SAME_TAIL"}
    return {"status": "EXACT_ALIGNED_NATIVE_DRAWS", "thresholds_at_least": pairs}


def _secondary_under_primary_suppression(r, a, control, rule, observed):
    """Joint empirical event, never a product of two marginal probabilities."""
    if rule is None:
        return {"status": "UNAVAILABLE_NO_EXPLICIT_PRIMARY_RULE"}
    t = _draws(control)
    status = _aligned(r, control, a, t)
    primary = {"primary_player_id": rule["primary_player_id"],
               "primary_targets_at_most": rule["max_primary_targets"]}
    if status != "EXACT_ALIGNED_NATIVE_DRAWS":
        return {"status": status, **primary}
    if (t < 0).any() or not (t == np.floor(t)).all():
        return {"status": "UNAVAILABLE_INVALID_PRIMARY_TARGET_COUNTS", **primary}
    suppressed = t <= rule["max_primary_targets"]
    n = len(a)
    suppression_n = int(suppressed.sum())

    def at_least(threshold):
        hits = int(((a >= threshold) & suppressed).sum())
        return {"joint_hits": hits, "n": n, "suppression_n": suppression_n,
                "joint_probability": hits / n,
                "conditional_probability_given_primary_suppression": hits / suppression_n if suppression_n else None}

    return {"status": status if suppression_n else "EXACT_ALIGNED_NO_SUPPRESSION_DRAWS",
            "thresholds_at_least": {str(line): at_least(line) for line in THRESHOLDS},
            "market_line_tails": [
                {"book": q["book"], "line": q["line"],
                 "over_market_line_by": [
                     {"yards": x["yards"], "threshold_at_least": x["threshold_at_least"],
                      **at_least(x["threshold_at_least"])} for x in q["over_market_line_by"]]}
                for q in observed["lines"]],
            **primary}


def _summarize(r, metric, quotes=(), cutoff=None, primary=None, rule=None, control=None):
    a = _draws(r)
    stats = (r.get("distribution") or {}) if r else {}
    if a is not None:
        p90, p95 = np.percentile(a, [90, 95])
        mean, p90, p95 = float(a.mean()), float(p90), float(p95)
    else:
        mean, p90, p95 = (_float(stats.get(k)) for k in ("mean", "p90", "p95"))
    out = {"expected": mean, "p90": p90, "p95": p95}
    if metric in YARDS:
        tails = {str(line): _tail(r, line, a) for line in THRESHOLDS}
        market_tails = _market_tail(r, quotes, cutoff, a)
        out.update(thresholds_at_least=tails, market_line_tails=market_tails,
                   primary_tail_contrast=_paired(r, primary, a),
                   secondary_under_primary_suppression=_secondary_under_primary_suppression(r, a, control, rule, market_tails))
    else:
        tails = {}
    modeled = a is not None or any(v is not None for v in tails.values()) or (metric == "targets" and _tail(r, 0, a) is not None)
    known_summary = all(out[k] is not None for k in ("expected", "p90", "p95"))
    out["evidence_status"] = ("EMPIRICAL_WITH_SUMMARY" if modeled and known_summary else
                              "EMPIRICAL_PARTIAL" if modeled else
                              "SUMMARY_ONLY" if any(v is not None for v in (mean, p90, p95)) else "UNAVAILABLE")
    return out


def build_breakout_board(census, series, quotes=(), *, paired_primary=(), primary_suppression=(), as_of=None):
    """Keep a row for every established census entry, even when unmodeled.

    Census: game_id/player_id, optional player_name, team, role, disposition,
    tags (defensive_shell/alignment/personnel/scheme).
    Series: game_id/player_id/method/scenario, metric or market and native
    draws or saved distribution/exact_market_counts. Mode separates neutral
    and matchup records; case_id separates outer cases.
    Quotes: game_id/player_id/market/book/line/source/observed_utc. No quote without as_of.
    Paired primary: same keys as series, paired_sample_id and ordered unique trial_ids.
    Primary suppression: game_id/player_id of the secondary; method/scenario and optional
    mode/case_id; explicitly supplied primary_player_id and integer max_primary_targets.
    """
    cutoff = _stamp(as_of)
    if as_of is not None and cutoff is None:
        raise ValueError("as_of needs a timezone")
    observed = defaultdict(list)
    for q in quotes:
        if _metric(q) in YARDS:
            observed[(*_identity(q), _metric(q))].append(q)

    def indexed(records):
        out = defaultdict(dict)
        for r in records:
            metric = _metric(r)
            if not metric or not r.get("player_id"):
                continue
            method, scenario = r.get("method"), r.get("scenario")
            if not isinstance(method, str) or not method or not isinstance(scenario, str) or not scenario:
                raise ValueError("records must carry method and scenario")
            key = (method, scenario, r.get("mode"), r.get("case_id"), metric)
            ix = out[_identity(r)]
            if key in ix:
                raise ValueError(f"ambiguous model series: {_identity(r)!r}, {key!r}")
            ix[key] = r
        return out

    idx, primary = indexed(series), indexed(paired_primary)
    census_rows = list(census)
    identities = {_identity(c) for c in census_rows}
    rules = {}
    for rule in primary_suppression:
        game, candidate_id = _identity(rule)
        scope = (rule.get("method"), rule.get("scenario"), rule.get("mode"), rule.get("case_id"))
        primary_id, limit = rule.get("primary_player_id"), rule.get("max_primary_targets")
        key = (game, candidate_id, *scope)
        if (not isinstance(primary_id, str) or not primary_id or primary_id == candidate_id
                or (game, primary_id) not in identities or (game, candidate_id) not in identities
                or type(limit) is not int or limit < 0 or not all(isinstance(s, str) and s for s in scope[:2])
                or key in rules):
            raise ValueError("invalid or ambiguous explicit primary suppression rule")
        rules[key] = rule
    rows, seen = [], set()
    for c in census_rows:
        key = _identity(c)
        if key in seen:
            raise ValueError(f"duplicate census identity: {key!r}")
        seen.add(key)
        by = idx.get(key, {})
        cases = list(dict.fromkeys(k[:4] for k in by)) or [(None, None, None, None)]
        tags = c.get("tags") or {}
        tag_output = {k: tags.get(k) if k in tags else c.get(k) for k in TAG_FIELDS}
        disposition = c.get("disposition") or c.get("classification")
        availability = c.get("availability")
        excluded = str(availability or disposition).lower() in {"unavailable", "excluded", "inactive", "out"}
        uncertain = str(availability).lower() == "unknown"
        for method, scenario, mode, case_id in cases:
            prefix = (method, scenario, mode, case_id)
            rule = rules.get((*key, *prefix))
            control = idx.get((key[0], rule["primary_player_id"]), {}).get((*prefix, "targets")) if rule else None
            info = {m: _summarize(by.get((*prefix, m)), m, observed.get((*key, m), ()),
                                 cutoff, primary.get(key, {}).get((*prefix, m)), rule, control)
                    for m in ("targets", *YARDS)}
            available = any(info[m]["evidence_status"] != "UNAVAILABLE" for m in info)
            conditional = any(by.get((*prefix, m), {}).get("conditional") is True for m in info)
            conditional = conditional or scenario not in (None, "unconditional", "baseline")
            if excluded or not available:
                status = "UNAVAILABLE"
            elif conditional or uncertain:
                status = "CONDITIONAL"
            else:
                status = "CANDIDATE"
            rows.append(dict(game_id=key[0], player_id=key[1], player_name=c.get("player_name") or c.get("player") or c.get("name"),
                             team=c.get("team"), role=c.get("role") or c.get("position"),
                             census_disposition=disposition, availability=availability, method=method, scenario=scenario, mode=mode,
                             case_id=case_id, status=status, tags=tag_output, **info,
                             research_only=True, projection_ready=False))
    return {"schema": "sim-v7-breakout-board/1", "research_only": True, "projection_ready": False,
            "as_of": as_of, "census_count": len(seen), "rows": rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, help="JSON with census, series, optional quotes/paired_primary/as_of")
    a = ap.parse_args(argv)
    payload = json.loads(a.input.read_bytes())
    print(json.dumps(build_breakout_board(payload["census"], payload["series"], payload.get("quotes", ()),
                         paired_primary=payload.get("paired_primary", ()), primary_suppression=payload.get("primary_suppression", ()),
                         as_of=payload.get("as_of")), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
