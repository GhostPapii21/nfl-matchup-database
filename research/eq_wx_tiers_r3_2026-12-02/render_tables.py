"""Render the round-3 result tables (markdown) from results_r3_{block}.json.  python3 render_tables.py > tables.md"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
M = ("LL0", "LL20", "LL30", "LLc", "CRPS", "Brier0", "Brier20", "bias", "cov80", "cov90", "above_p90", "above_p95")


def f(v):
    return "" if v is None else (f"{v:.4f}" if abs(v) < 10 else f"{v:.2f}")


def block(b):
    d = json.load(open(os.path.join(HERE, f"results_r3_{b}.json")))
    print(f"\n## {d['label']}\n\nThreshold: {d['threshold']}. Market lines: {d['market_lines']}. Bootstrap: {d['bootstrap']}. Rule: {d['rule']}.\n")
    for mk in ("rec_yds", "rush_yds"):
        x = d[mk]
        print(f"\n### {mk}: {x['n_rows']} rows, {x['n_games']} games; tiers {x['tier_counts']}\n")
        print("| variant | " + " | ".join(M) + " | slope line+20 [90%] |")
        print("|---" * (len(M) + 2) + "|")
        for v, a in x["absolute"].items():
            s = a.get("slope_line+20") or {}
            print(f"| {v} | " + " | ".join(f(a.get(k)) for k in M) + f" | {f(s.get('slope'))} [{f(s.get('lo90'))}, {f(s.get('hi90'))}] |")
        print("\nPaired differences (A minus B; negative LL/CRPS = A better), mean [90% CI], PASS by the preregistered rule:\n")
        print("| comparison | LL0 | LL20 | LLc | CRPS | PASS |\n|---|---|---|---|---|---|")
        for c, r in x["comparisons"].items():
            cell = lambda k: f"{f(r[k]['mean'])} [{f(r[k]['lo90'])}, {f(r[k]['hi90'])}]"
            print(f"| {c} | {cell('LL0')} | {cell('LL20')} | {cell('LLc')} | {cell('CRPS')} | {'PASS' if r['PASS'] else 'fail'} |")
        print("\nBy tier (LLc, CRPS, bias, share above P90; LOW_N flagged):\n")
        print("| tier | variant | n | LLc | CRPS | bias | above_p90 |\n|---|---|---|---|---|---|---|")
        for t, vs in x["by_tier"].items():
            for v, a in vs.items():
                if v in ("mc", "W_vol", "X_script", "U", "T", "TH"):
                    print(f"| {t} | {v} | {a['n_rows']}{' LOW_N' if a.get('LOW_N') else ''} | {f(a['LLc'])} | {f(a['CRPS'])} | {f(a['bias'])} | {f(a['above_p90'])} |")
        print(f"\nPromotion: {x['promotion']}\n")


if __name__ == "__main__":
    block("indep")
    block("fit")
