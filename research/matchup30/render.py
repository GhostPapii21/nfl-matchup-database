"""Render a precomputed, zero-weight 30-zone research grid as standalone HTML."""
from __future__ import annotations

import argparse
import hashlib
from html import escape
import json
import math
from pathlib import Path

LANES = ("left", "middle", "right")
BANDS = ("<-10", "-10 to <-5", "-5 to <0", "0–4", "5–9", "10–14",
         "15–19", "20–24", "25–29", "30+")
INTERVALS = ("(-∞, -10)", "[-10, -5)", "[-5, 0)", "[0, 5)", "[5, 10)",
             "[10, 15)", "[15, 20)", "[20, 25)", "[25, 30)", "[30, ∞)")
COLORS = {"insufficient": "#e5e7eb", "neutral": "#fef9c3",
          "strong": "#d1fae5", "vulnerable": "#ffedd5", "high vulnerability": "#fee2e2"}


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError("counts must be nonnegative integers")
    return value


def metric(value):
    if value is None:
        return "Unavailable"
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("nonfinite or invalid metric")
    return f"{value:.2f}"


def render(raw, provenance, before_week):
    if not provenance.strip() or not 1 <= before_week <= 19:
        raise ValueError("source provenance and an exclusive week cutoff are required")
    doc = json.loads(raw)
    if doc.get("projection_ready") is not False or type(doc.get("numerical_weight")) not in (int, float) or doc["numerical_weight"] != 0:
        raise ValueError("refusing a grid not marked research-only and zero-weight")
    if doc.get("before_week", before_week) != before_week:
        raise ValueError("grid and requested cutoff disagree")
    rows = doc["cells"]
    by = {(c["depth"], c["lane"]): c for c in rows}
    if len(rows) != 30 or set(by) != {(b, l) for b in BANDS for l in LANES}:
        raise ValueError("expected exactly the 30 unique depth/lane cells")
    total, unknown = count(doc["target_count"]), count(doc["unknown_destination"])
    known = sum(count(c["targets"]) for c in rows)
    if known + unknown != total:
        raise ValueError("known and unknown targets do not reconcile to the denominator")
    text = ["""<!doctype html><html lang="en"><meta charset="utf-8"><title>30-zone research map</title>
<style>body{font:16px system-ui;max-width:1000px;margin:2rem auto;padding:1rem}table{border-collapse:collapse;width:100%}td,th{border:1px solid #777;padding:.6rem;text-align:left;vertical-align:top}small{font-size:.85rem}code{overflow-wrap:anywhere}</style>
<h1>30-zone receiving research map</h1>""",
            f"<p>Input source: {escape(provenance)}. Input SHA-256: <code>{hashlib.sha256(raw).hexdigest()}</code>.</p>",
            f"<p>Operator-supplied exclusive cutoff: before Week {before_week}. Known destinations: {known}/{total}. "
            f"<strong style='background:#e5e7eb'>Unknown destination: {unknown}/{total}</strong>.</p>",
            "<p>Research only. Zero model weight. N is observed targets in each cell. Gray means insufficient or unavailable; "
            "no value was imputed. Green ≤0.85×; yellow &gt;0.85× to &lt;1.15×; orange 1.15× to &lt;1.35×; red ≥1.35×. A league denominator not exported by the source remains unavailable.</p>",
            "<table><caption>Air-yard intervals; depth boundaries do not overlap</caption><thead>"
            "<tr><th scope='col'>Air yards</th>" + "".join(f"<th scope='col'>{l.title()}</th>" for l in LANES) + "</tr></thead><tbody>"]
    for band, interval in zip(BANDS, INTERVALS):
        text.append(f"<tr><th scope='row'>{escape(interval)}</th>")
        for lane in LANES:
            c = by[band, lane]
            n, completions = c["targets"], count(c["completions"])
            if completions > n:
                raise ValueError("cell completions exceed observed targets")
            ratio = metric(c.get("relative_ypt"))
            observed_ratio = c.get("relative_ypt")
            if n < 12 or c.get("league_ypt") is None or ratio == "Unavailable":
                shade = "insufficient"
            elif observed_ratio <= 0.85:
                shade = "strong"
            elif observed_ratio < 1.15:
                shade = "neutral"
            elif observed_ratio < 1.35:
                shade = "vulnerable"
            else:
                shade = "high vulnerability"
            league = c.get("league_targets")
            league_n = "Unavailable" if league is None else str(count(league))
            text.append(f"<td style='background:{COLORS[shade]}'><strong>{escape(shade.title())}</strong><br>"
                        f"Targets: {n}; catches: {completions}<br><small>YPT: {metric(c.get('yards_per_target'))}; "
                        f"league YPT: {metric(c.get('league_ypt'))} (league N: {league_n}); "
                        f"relative YPT: {ratio}</small></td>")
        text.append("</tr>")
    return "\n".join(text + ["</tbody></table></html>"]) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--grid", required=True, type=Path)
    p.add_argument("--source", required=True, help="Source file or URL and exact revision / time")
    p.add_argument("--before-week", required=True, type=int)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args(argv)
    with a.grid.open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        p.error("grid exceeds 1 MiB")
    try:
        markup = render(raw, a.source, a.before_week)
        with a.out.open("x", encoding="utf-8") as stream:
            stream.write(markup)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
