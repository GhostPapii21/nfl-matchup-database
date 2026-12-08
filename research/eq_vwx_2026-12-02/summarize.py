"""Compact tables from results_*.json -> SUMMARY.md (headline numbers only; full detail stays in the JSON)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def ci(d):
    return f"{d['mean']:+.4f} [{d['lo90']:+.4f}, {d['hi90']:+.4f}]"


def wx(block, label):
    r = json.load(open(os.path.join(HERE, f"results_{block}.json")))
    L = [f"\n### {label}: {r['season']} ({r['n_rec_rows']} receiving rows / {r['n_rec_games']} games; {r['n_rush_rows']} rushing rows / {r['n_rush_games']} games)\n"]
    for mk, ks in (("rec_yds", ("line+0", "line+10", "line+20", "line+30")), ("receptions", ("line+0", "line+1", "line+2")),
                   ("rush_yds", ("line+0", "line+10", "line+20", "line+30")), ("carries", ("line+0", "line+3"))):
        R = r[mk]
        ms = list(R["crps"])
        L.append(f"\n**{mk}** (line = stored proxy line)\n")
        L.append("| method | CRPS | CRPS − mc [90% CI] | " + " | ".join(f"{k} Brier / log loss" for k in ks) + " | " +
                 " | ".join(f"{k} Δlog loss vs mc [90% CI]" for k in ks) + " | above P90 / P95 |")
        L.append("|" + "---|" * (3 + 2 * len(ks) + 1))
        for m in ms:
            row = [m, f"{R['crps'][m]:.3f}", ci(R['crps_vs_mc'][m]) if m != "mc" else "–"]
            for k in ks:
                t = R["thresholds"][k][m]
                row.append(f"{t['brier']:.4f} / {t['logloss']:.4f}")
            for k in ks:
                t = R["thresholds"][k][m]
                row.append(ci(t["logloss_vs_mc"]) if m != "mc" else "–")
            tc = R["tail_coverage"][m]
            row.append(f"{tc['above_p90']:.3f} / {tc['above_p95']:.3f}")
            L.append("| " + " | ".join(row) + " |")
        L.append("\nBase rates: " + ", ".join(f"{k} {R['thresholds'][k]['base_rate']:.3f}" for k in ks) +
                 ". Calibration slope at line+20 (1 = calibrated): " +
                 ", ".join(f"{m} {R['thresholds'][ks[min(2, len(ks)-1)]][m]['recal']['slope']:.2f}" for m in ms) + "\n")
    if "script_diag" in r:
        L.append("Script dependence (mean simulated carries when the team leads ≥75% of the game vs ≤25%): " +
                 "; ".join(f"{k}: {v['mean_carries_lead_share_ge_0.75']} vs {v['mean_carries_lead_share_le_0.25']}" for k, v in r["script_diag"].items()) + "\n")
    if "spatial_fixed" in r:
        for mk, blk in r["spatial_fixed"].items():
            L.append(f"\nSpatial whole-play (sp) at its stored fixed thresholds, {mk} (n={blk['n_matched']}): " + "; ".join(
                f"{t}: sp LL {e['sp']['logloss']:.4f}, mc {e['mc']['logloss']:.4f}, best new " +
                min(((m, v['logloss']) for m, v in e.items() if m not in ('base_rate', 'sp', 'mc', 'gr')), key=lambda z: z[1])[0] +
                f" {min(v['logloss'] for m, v in e.items() if m not in ('base_rate', 'sp', 'mc', 'gr')):.4f}"
                for t, e in blk.items() if t != "n_matched") + "\n")
    if "book_lines" in r:
        for mk, blk in r["book_lines"].items():
            if mk.startswith("alt"):
                L.append(f"\n{mk}: {blk['n_rungs']} rungs / {blk['n_player_games']} player-games; book breakeven Brier {blk['book_breakeven_with_vig']['brier']:.4f}; " +
                         ", ".join(f"{m} Brier {v['brier']:.4f}" + (f" (ΔLL vs mc {ci(v['logloss_vs_mc'])})" if 'logloss_vs_mc' in v else "")
                                   for m, v in blk.items() if isinstance(v, dict) and 'brier' in v and m != 'book_breakeven_with_vig') + "\n")
            else:
                L.append(f"\n{mk} real book main lines ({blk['n']} lines / {blk['n_games']} games, 2026 wk10-12): " + "; ".join(
                    f"{k}: base {e['base_rate']:.3f}" + (f", book no-vig Brier {e['book_no_vig']['brier']:.4f}" if 'book_no_vig' in e else "") + ", " +
                    ", ".join(f"{m} {v['brier']:.4f}" for m, v in e.items() if isinstance(v, dict) and m != 'book_no_vig')
                    for k, e in blk.items() if k.startswith("line")) + "\n")
    return "\n".join(L)


def v(block, label):
    r = json.load(open(os.path.join(HERE, f"results_v_{block}.json")))
    L = [f"\n### {label}: {r['season']} ({r['return_events']} return games, {r['return_events_with_evidence']} with injury-report evidence)\n",
         "| usage | n | CRPS B0 / B1 / V | V − B0 [90% CI] | V − B1 [90% CI] | full-workload log loss B1 / V | V − B1 [90% CI] |", "|---|---|---|---|---|---|---|"]
    for m, d in r["workload"].items():
        if "crps" not in d:
            L.append(f"| {m} | {d['n']} | {d['status']} | | | | |")
            continue
        f = d["full_workload_(>=80%_of_baseline)"]
        L.append(f"| {m} | {d['n']} | {d['crps']['B0_point_baseline']:.4f} / {d['crps']['B1_pooled']:.4f} / {d['crps']['V']:.4f} | {ci(d['crps_V_minus_B0'])} | {ci(d['crps_V_minus_B1'])} | {f['B1']['logloss']:.4f} / {f['V']['logloss']:.4f} | {ci(f['V_minus_B1_logloss'])} |")
    a = r["availability"]
    L.append(f"\nAvailability (n={a['n']}, played {a['played_rate']:.3f}): status-only log loss {a['status_only']['logloss']:.4f} vs V {a['V']['logloss']:.4f}, "
             f"V − status {ci(a['V_minus_status_logloss'])}; Questionable only (n={a['n_questionable']}): {ci(a['questionable_only']['V_minus_status'])}. Routes: {r['routes']}\n")
    return "\n".join(L)


if __name__ == "__main__":
    out = ["# Equations V / W / X: headline tables (generated by summarize.py)\n"]
    out.append("## W and X")
    out.append(wx("indep", "INDEPENDENT (reserved, scored once after the freeze)"))
    out.append(wx("explore", "EXPLORATORY (already-examined block)"))
    out.append(wx("fit", "FIT (in-sample for settings)"))
    out.append("\n## V")
    out.append(v("indep", "INDEPENDENT"))
    out.append(v("explore", "EXPLORATORY"))
    open(os.path.join(HERE, "SUMMARY.md"), "w").write("\n".join(out))
    print("\n".join(out))
