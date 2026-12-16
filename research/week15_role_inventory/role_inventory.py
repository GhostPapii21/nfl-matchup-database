"""Descriptive multi-label tags from the exact #316 Week 15 export, not model inputs."""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

BLOB = "1113cbd19b05cdd7b512eee6deeabff836be3ba8"
UNMEASURED = ("slot_separator", "contested_catcher", "measured_yac_creator", "route_alignment",
              "rb_lane_role", "rb_contact_role", "rb_pass_protection", "te_blocking", "te_seam_alignment")


def number(row, key):
    try:
        value = float(row[key])
    except (KeyError, TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def label(row):
    games = number(row, "g_l7")
    tgt = number(row, "tgt_pg_l7")
    carr = number(row, "car_pg_l7")
    sample = number(row, "n_targets_profile")
    enough_games = games is not None and games >= 4
    receiving = enough_games and tgt is not None and tgt >= 2.5 and sample is not None and sample >= 10
    rushing = enough_games and carr is not None and carr >= 4
    roles = []
    def check(field, threshold, tag):
        x = number(row, field)
        if x is not None and x >= threshold:
            roles.append(tag)
    if receiving:
        check("deep_share_l7", .18, "vertical_target_usage_proxy")
        check("short_share_l7", .65, "short_target_usage_proxy")
        check("tgt_share_l7", .18, "high_target_share_proxy")
        check("checkdown_rate_l7", .30, "checkdown_usage_proxy")
        check("expl_rate_l7", .13, "explosive_reception_outcome_proxy")
        check("rz_tgt_share_l7", .25, "red_zone_target_usage_proxy")
        if row["pos"] == "RB":
            roles.append("receiving_back_usage_proxy")
    if row["pos"] == "RB" and rushing:
        check("carry_share_l7", .55, "backfield_volume_proxy")
        check("rz_carry_share_l7", .50, "red_zone_carry_usage_proxy")
    return {"roles": ";".join(roles),
            "receiving_gate": "descriptive_sample_pass" if receiving else "insufficient_or_missing",
            "rushing_gate": ("descriptive_sample_pass" if rushing else "insufficient_or_missing")
                            if row["pos"] == "RB" else "not_applicable"}


def run(source, output, receipt):
    raw = source.read_bytes()
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if blob != BLOB:
        raise ValueError("not the exact published #316 feature export")
    with source.open(newline="") as fp:
        rows = list(csv.DictReader(fp))
    keys = ("team", "opp", "player_id", "name", "pos", "qb_id", "spray_source", "g_l7",
            "n_targets_profile", "tgt_pg_l7", "car_pg_l7", "short_share_l7", "deep_share_l7",
            "tgt_share_l7", "checkdown_rate_l7", "expl_rate_l7", "rz_tgt_share_l7",
            "carry_share_l7", "rz_carry_share_l7")
    output_rows = []
    for row in rows:
        output_rows.append({k: row[k] for k in keys} | label(row) |
                           dict.fromkeys(UNMEASURED, "unknown_no_direct_denominator"))
    assert len(output_rows) == 344
    assert len({r["team"] for r in output_rows}) == 32
    assert len({(r["team"], r["player_id"]) for r in output_rows}) == 344
    with output.open("w", newline="") as fp:
        writer = csv.DictWriter(fp, output_rows[0])
        writer.writeheader()
        writer.writerows(output_rows)
    result = dict(source_git_blob=blob, output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                  team_count=32, player_rows=len(rows), broad_role_counts=Counter(r["pos"] for r in rows),
                  roles=Counter(tag for r in output_rows for tag in r["roles"].split(";") if tag),
                  multi_label_rows=sum(";" in r["roles"] for r in output_rows),
                  no_proxy_label_rows=sum(not r["roles"] for r in output_rows),
                  receiving_gate_counts=Counter(r["receiving_gate"] for r in output_rows),
                  rushing_gate_counts=Counter(r["rushing_gate"] for r in output_rows),
                  unknown_axis_rows={k: len(rows) for k in UNMEASURED},
                  profile_targets_missing=sum(number(r, "n_targets_profile") is None for r in rows),
                  raw_rolling_target_carry_team_opportunity_denominator_rows=0,
                  research_only=True, projection_ready=False, production_weight=0.0)
    receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "output", "receipt"):
        ap.add_argument(arg, type=Path)
    run(**vars(ap.parse_args()))
