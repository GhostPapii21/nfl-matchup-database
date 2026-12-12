"""Render reads.json as a one-page markdown sheet (per game: step up / agree / fade, then slips)."""
import json, sys
from pathlib import Path
d = json.load(open(Path(sys.argv[1]) / "reads.json"))
P = d["players"]
st = lambda m: "rec" if m == "rec_yds" else "rush"
def rung(r, lo, hi):
    c = [x for x in r["rungs"] if lo <= x["off"] <= hi]
    return min(c, key=lambda x: abs(x["off"] - (lo + hi) / 2)) if c else None
out = ["# Sunday wk13 reads (FanDuel lines pulled " + min(d["lines_retrieved_utc"].values()) + ")", "",
       "Engines re-run 2026-12-05 on that morning's boards. **Re-run after inactives (~90 min before kickoff).**",
       "Read = our chance the rung clears (FanDuel price, de-vigged and tilted by our engine gap). Backtest: README.md.", "",
       "- **STEP UP**: engine median 15%+ over FanDuel's line. Only lines of 20 or less are backed by the backtest (+20 rung hit 29% vs 18% priced). Bigger lines lost.",
       "- **AGREE**: FanDuel has it. No leg unless you need one.",
       "- **FADE**: engine median 15%+ under. Skip the over at every rung (overs lost 8-17%). Unders were a coin flip, so this isn't a bet on the under.",
       "- CHECK NEWS = the engine has him at less than half the line. Usually the engine thinks he's limited or out; confirm before acting. QB rushing reads are weak (the sim under-models designed QB runs).", ""]
for gid in sorted({r["game_id"] for r in P}):
    rows = [r for r in P if r["game_id"] == gid]
    out.append(f"## {gid[8:].replace('_', ' @ ', 1) if False else gid[8:]}")
    for act in ("STEP_UP", "AGREE", "FADE"):
        rs = sorted([r for r in rows if r["action"] == act], key=lambda r: -r["gap"])
        if not rs: continue
        if act == "STEP_UP":
            out.append("**Step up**")
            for r in rs:
                m, a10, a20 = rung(r, 0, 0), rung(r, 5, 14.9), rung(r, 15, 25)
                f = lambda x: "-" if x is None else f'{x["rung"]:g}+ {x["price"]:+d} read {x["read"]:.0%} (FD {x["fanduel_chance"]:.0%})'
                out.append(f'- {r["player"]} {st(r["mk"])} line {r["line"]:g}, ours {r["engine_median"]:g} ({r["gap"]:+.0%}) '
                           f'{"BACKED" if r["line"] <= 20 else "not backed (big line)"} | main {f(m)} | +10 {f(a10)} | +20 {f(a20)}')
        else:
            out.append(f'**{"Agree" if act == "AGREE" else "Fade (skip overs)"}:** ' +
                       ", ".join(f'{r["player"]} {st(r["mk"])} {r["line"]:g} (ours {r["engine_median"]:g}{", CHECK NEWS" if r["gap"] <= -0.5 and r["line"] >= 20 else ""})' for r in rs))
    ne = [r for r in rows if r["action"] == "NO_ENGINE"]
    if ne: out.append("_No engine row (check status): " + ", ".join(f'{r["player"]} {st(r["mk"])}' for r in ne) + "_")
    out.append("")
names = {"step_up_singles_line+20": "Step-up singles, +20 rung (backed players)", "step_up_2leg_main": "Step-up 2-leg, main lines (backed players)",
         "step_up_2leg_line+10": "Step-up 2-leg, +10 rungs (backtest went 0/24: longshot stacking is bad)",
         "anchor_3leg_step_up_players": "Anchor 3-leg, any rung of step-up players with read 75%+ (backtest 17/22, +33%)",
         "same_game_2leg": "Same-game 2-leg (legs act independent; FanDuel SGP pays less than shown)"}
out.append("# Slips (read = our hit chance, FD = FanDuel's implied, payout = parlay of the leg prices)")
for k, v in d["slips"].items():
    out.append(f"## {names.get(k, k)}")
    for s in v: out.append(f'- read {s["read_hit"]:.0%} / FD {s["fanduel_implied"]:.0%} / {s["payout_decimal"]:.2f}x: ' + " + ".join(s["legs"]))
    out.append("")
Path(sys.argv[1], "SUNDAY_READS.md").write_text("\n".join(out))
print("\n".join(out)[:7000])
