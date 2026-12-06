"""Backtest harness (deliverable 5): one call scores any model or strategy on every required metric.

  report = evaluate(name, rows=..., bets=..., out_dir=...)

rows: every prediction the model made (not only bets), for probability scoring. Columns:
  y (1 = our side won, 0 = lost; pushes dropped), p_model, optional p_market (de-vigged CLOSING prob of the same side),
  plus the leakage columns (kickoff_utc, bet_utc or model_asof_utc, feature_asof_utc, train_max_kickoff_utc) if known.
bets: the rows the strategy would bet. Columns: game_id, kickoff_utc, bet_utc, american, p_model, p_push (opt),
  result (win/push/lose or None), optional clv_prob_points, clv_pct, beat_close, close_utc.
Writes <out_dir>/<name>.json, .md and .html (calibration chart, bankroll path).
"""
from __future__ import annotations

import html
import json
from pathlib import Path

import numpy as np
import pandas as pd

from wf_backtest import leakage
from wf_backtest import metrics as M

BLUE, ORANGE, INK, INK2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"


def evaluate(name: str, rows: pd.DataFrame | None = None, bets: pd.DataFrame | None = None, out_dir: str | Path | None = None,
             start_bankroll: float = 100.0, fraction: float = 0.25, cap: float = 0.02, slot_cap: float | None = 0.10, notes: list[str] | None = None) -> dict:
    rep: dict = {"name": name, "notes": notes or []}
    # ---------------------------------------------------------------- probability scoring
    if rows is not None and len(rows):
        r, leak_r = leakage.check(rows)
        r = r.dropna(subset=["y", "p_model"])
        rep["leakage_rows"] = leak_r
        s = {"n": len(r), "log_loss_model": M.log_loss(r.p_model, r.y), "brier_model": M.brier(r.p_model, r.y)}
        if "p_market" in r and r.p_market.notna().any():
            m = r.dropna(subset=["p_market"])
            s.update({"n_with_market": len(m), "log_loss_model_same_rows": M.log_loss(m.p_model, m.y),
                      "log_loss_market": M.log_loss(m.p_market, m.y), "brier_model_same_rows": M.brier(m.p_model, m.y),
                      "brier_market": M.brier(m.p_market, m.y)})
            s["beats_market_log_loss"] = s["log_loss_model_same_rows"] < s["log_loss_market"]
            d = _ll_diff_ci(m)
            s["log_loss_diff_model_minus_market"], s["log_loss_diff_ci"] = d
            rep["calibration_market"] = M.calibration_table(m.p_market, m.y).to_dict("records")
        rep["probability"] = s
        rep["calibration_model"] = M.calibration_table(r.p_model, r.y).to_dict("records")
    # ---------------------------------------------------------------- bets
    if bets is not None and len(bets):
        b, leak_b = leakage.check(bets)
        rep["leakage_bets"] = leak_b
        b = b.copy()
        b["profit"] = [M.profit_per_unit(x, a) for x, a in zip(b.result, b.american)]
        g = b.dropna(subset=["profit"])
        roi = M.roi_ci(g.profit.to_numpy(), g.game_id.to_numpy())
        out = {"bets": len(b), "graded": len(g), "wins": int((g.result == "win").sum()), "pushes": int((g.result == "push").sum()),
               "roi": roi["roi"], "roi_ci": [roi["lo"], roi["hi"]], "games": roi["clusters"],
               "sample_note": M.sample_note(len(g))}
        if "clv_prob_points" in b and b.clv_prob_points.notna().any():
            c = b.dropna(subset=["clv_prob_points"])
            out.update({"n_clv": len(c), "clv_prob_points": float(c.clv_prob_points.mean()),
                        "clv_pct": float(c.clv_pct.mean()), "beat_close_share": float(c.beat_close.astype(bool).mean())})
        else:
            out["n_clv"] = 0
        path = M.kelly_path(g, start_bankroll, fraction, cap, slot_cap)
        if len(path):
            dd = M.max_drawdown(np.r_[start_bankroll, path.bankroll.to_numpy()])
            raw = M.kelly_path(g, start_bankroll, fraction, cap, None)
            dd_raw = M.max_drawdown(np.r_[start_bankroll, raw.bankroll.to_numpy()])
            out.update({"kelly_fraction": fraction, "stake_cap": cap, "slot_cap": slot_cap, "start_bankroll": start_bankroll,
                        "end_bankroll": float(path.bankroll.iloc[-1]), "max_drawdown": dd["max_drawdown"],
                        "slots": len(path), "max_slot_exposure_uncapped": float(raw.exposure.max()),
                        "end_bankroll_no_slot_cap": float(raw.bankroll.iloc[-1]), "max_drawdown_no_slot_cap": dd_raw["max_drawdown"]})
        rep["bets"] = out
        rep["_path"] = path
    if out_dir:
        write(rep, Path(out_dir))
    return rep


def _ll_diff_ci(m: pd.DataFrame, n_boot: int = 2000, seed: int = 3):
    """Mean per-row log-loss difference (model - market) with a game-clustered bootstrap 95% CI."""
    eps = 1e-12
    lm = -(m.y * np.log(np.clip(m.p_model, eps, 1)) + (1 - m.y) * np.log(np.clip(1 - m.p_model, eps, 1)))
    lk = -(m.y * np.log(np.clip(m.p_market, eps, 1)) + (1 - m.y) * np.log(np.clip(1 - m.p_market, eps, 1)))
    d = (lm - lk).to_numpy()
    cl = m.game_id.to_numpy() if "game_id" in m else np.arange(len(m))
    c = pd.Series(d).groupby(cl).agg(["sum", "size"])
    s, n = c["sum"].to_numpy(), c["size"].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(c), size=(n_boot, len(c)))
    boots = s[idx].sum(1) / n[idx].sum(1)
    return float(d.mean()), [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]


# -------------------------------------------------------------------------------------------- output
def _fmt(x, pct=False, d=3):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "n/a"
    return f"{x * 100:+.1f}%" if pct else f"{x:.{d}f}"


def to_markdown(rep: dict) -> str:
    L = [f"# Backtest: {rep['name']}", ""] + [f"- {n}" for n in rep["notes"]] + [""]
    if "probability" in rep:
        p = rep["probability"]
        L += ["## Probability accuracy (all predictions, pushes dropped)", "",
              f"- Predictions scored: {p['n']}. Leakage checks: {rep['leakage_rows']}.",
              f"- Log loss: model {_fmt(p['log_loss_model'], d=4)}; Brier {_fmt(p['brier_model'], d=4)}."]
        if "log_loss_market" in p:
            lo, hi = p["log_loss_diff_ci"]
            L += [f"- Same {p['n_with_market']} rows vs the de-vigged close: log loss model {_fmt(p['log_loss_model_same_rows'], d=4)} "
                  f"vs market {_fmt(p['log_loss_market'], d=4)}; Brier {_fmt(p['brier_model_same_rows'], d=4)} vs "
                  f"{_fmt(p['brier_market'], d=4)}. Difference {p['log_loss_diff_model_minus_market']:+.4f} "
                  f"(95% CI {lo:+.4f} to {hi:+.4f}). **{'Model beats' if p['beats_market_log_loss'] else 'Market beats'} the close.**"]
        L += ["", "Calibration (model):", "", "| bucket | n | predicted | actual | 95% range |", "|---|---:|---:|---:|---|"]
        for c in rep["calibration_model"]:
            L.append(f"| {c['bucket']} | {c['n']} | {c['predicted']:.3f} | {c['actual']:.3f} | {c['lo']:.2f}-{c['hi']:.2f} |")
    if "bets" in rep:
        b = rep["bets"]
        L += ["", "## Bets", "", f"- Leakage checks: {rep['leakage_bets']}.",
              f"- {b['bets']} bets, {b['graded']} graded across {b['games']} games; {b['wins']} wins, {b['pushes']} pushes.",
              f"- Flat-stake ROI {_fmt(b['roi'], True)} (95% CI {_fmt(b['roi_ci'][0], True)} to {_fmt(b['roi_ci'][1], True)}, "
              "bootstrap by game). " + b["sample_note"]]
        if b.get("n_clv"):
            L.append(f"- CLV on {b['n_clv']} bets: {b['clv_prob_points'] * 100:+.2f} prob points, {_fmt(b['clv_pct'], True)}; "
                     f"beat the close {b['beat_close_share']:.0%}.")
        else:
            L.append("- CLV: not measurable (no later sharp quote than the bet).")
        if "end_bankroll" in b:
            sc = f", {b['slot_cap']:.0%} per kickoff slot" if b.get("slot_cap") else ""
            L.append(f"- {b['kelly_fraction']:g} Kelly, {b['stake_cap']:.0%} per-bet cap{sc}: bankroll {b['start_bankroll']:g} -> "
                     f"{b['end_bankroll']:.1f} over {b['slots']} kickoff slots; max drawdown {b['max_drawdown']:.1%}.")
            L.append(f"- Without the slot cap: bankroll -> {b['end_bankroll_no_slot_cap']:.1f}, max drawdown "
                     f"{b['max_drawdown_no_slot_cap']:.1%}; the busiest slot put {b['max_slot_exposure_uncapped']:.0%} of the bankroll at risk.")
    return "\n".join(L) + "\n"


def _svg_calibration(rep: dict, w=420, h=360) -> str:
    pad = 48
    X = lambda v: pad + v * (w - pad - 16)
    Y = lambda v: h - pad - v * (h - pad - 16)
    parts = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Calibration: predicted vs actual win rate">']
    for t in (0, .25, .5, .75, 1):
        parts += [f'<line x1="{X(0)}" y1="{Y(t)}" x2="{X(1)}" y2="{Y(t)}" stroke="{GRID}" stroke-width="1"/>',
                  f'<text x="{X(0) - 6}" y="{Y(t) + 4}" text-anchor="end" font-size="11" fill="{INK2}">{t:.0%}</text>',
                  f'<text x="{X(t)}" y="{Y(0) + 16}" text-anchor="middle" font-size="11" fill="{INK2}">{t:.0%}</text>']
    parts.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" stroke="{INK2}" stroke-dasharray="4 4" stroke-width="1"/>')
    series = [("Model", BLUE, rep.get("calibration_model", []))]
    if rep.get("calibration_market"):
        series.append(("Market close", ORANGE, rep["calibration_market"]))
    for label, col, rows in series:
        for c in [c for c in rows if c["n"] >= 10]:   # buckets under 10 are noise; they stay in the table
            tip = html.escape(f"{label} {c['bucket']}: predicted {c['predicted']:.1%}, actual {c['actual']:.1%}, n={c['n']}")
            parts += [f'<g><title>{tip}</title>',
                      f'<line x1="{X(c["predicted"])}" y1="{Y(c["lo"])}" x2="{X(c["predicted"])}" y2="{Y(c["hi"])}" stroke="{col}" stroke-width="2"/>',
                      f'<circle cx="{X(c["predicted"])}" cy="{Y(c["actual"])}" r="5" fill="{col}" stroke="#ffffff" stroke-width="2"/>',
                      f'<circle cx="{X(c["predicted"])}" cy="{Y(c["actual"])}" r="12" fill="transparent"/></g>']
    parts += [f'<text x="{(X(0) + X(1)) / 2}" y="{h - 8}" text-anchor="middle" font-size="12" fill="{INK}">Predicted win probability</text>',
              f'<text x="14" y="{(Y(0) + Y(1)) / 2}" text-anchor="middle" font-size="12" fill="{INK}" transform="rotate(-90 14 {(Y(0) + Y(1)) / 2})">Actual win rate</text>',
              "</svg>"]
    legend = "".join(f'<span style="margin-right:16px"><span style="display:inline-block;width:10px;height:10px;border-radius:5px;'
                     f'background:{c};margin-right:6px"></span>{l}</span>' for l, c, _ in series)
    return f'<div style="font-size:12px;color:{INK};margin:4px 0 8px">{legend}</div>' + "".join(parts)


def _svg_bankroll(path: pd.DataFrame, start: float, w=640, h=260) -> str:
    if path is None or not len(path):
        return "<p>No graded bets.</p>"
    vals = np.r_[start, path.bankroll.to_numpy()]
    lo, hi = min(vals.min(), start) * 0.98, max(vals.max(), start) * 1.02
    pad = 52
    X = lambda i: pad + i * (w - pad - 12) / max(len(vals) - 1, 1)
    Y = lambda v: h - 30 - (v - lo) / (hi - lo) * (h - 46)
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
    parts = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Bankroll path under fractional Kelly">']
    for t in np.linspace(lo, hi, 5):
        parts += [f'<line x1="{pad}" y1="{Y(t):.1f}" x2="{w - 12}" y2="{Y(t):.1f}" stroke="{GRID}"/>',
                  f'<text x="{pad - 6}" y="{Y(t) + 4:.1f}" text-anchor="end" font-size="11" fill="{INK2}">{t:.1f}</text>']
    parts += [f'<line x1="{pad}" y1="{Y(start):.1f}" x2="{w - 12}" y2="{Y(start):.1f}" stroke="{INK2}" stroke-dasharray="4 4"/>',
              f'<polyline points="{pts}" fill="none" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round"/>']
    labels = ["start"] + list(path.kickoff_utc)
    for i, v in enumerate(vals):
        parts.append(f'<g><title>{html.escape(str(labels[i]))}: {v:.2f}</title><rect x="{X(i) - 4:.1f}" y="16" width="8" '
                     f'height="{h - 46}" fill="transparent"/></g>')
    parts += [f'<text x="{(pad + w) / 2}" y="{h - 8}" text-anchor="middle" font-size="12" fill="{INK}">Kickoff slots in order</text>',
              "</svg>"]
    return "".join(parts)


def write(rep: dict, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    path = rep.pop("_path", None)
    slug = rep["name"].lower().replace(" ", "_")
    (out / f"{slug}.json").write_text(json.dumps(rep, indent=2, default=float))
    md = to_markdown(rep)
    (out / f"{slug}.md").write_text(md)
    if path is not None and len(path):
        path.to_csv(out / f"{slug}_bankroll.csv", index=False)
    body = html.escape(md).replace("\n", "<br>")
    page = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(rep["name"])}</title></head>'
            f'<body style="font-family:system-ui,sans-serif;color:{INK};background:#ffffff;max-width:760px;margin:24px auto">'
            f'<h2>Calibration</h2>{_svg_calibration(rep) if rep.get("calibration_model") else "<p>No predictions.</p>"}'
            f'<h2>Bankroll path</h2>{_svg_bankroll(path, rep.get("bets", {}).get("start_bankroll", 100.0))}'
            f'<h2>Report</h2><div style="font-size:13px;line-height:1.5">{body}</div></body></html>')
    (out / f"{slug}.html").write_text(page)
    rep["_path"] = path
