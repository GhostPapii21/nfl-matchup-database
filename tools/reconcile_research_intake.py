"""Bring conversational research (PR 290 / PR 291 intake files) into the learning loop, checked.

Each claim in research/learning_memory/week14_*.json was written from screenshots and conversation,
not the official record. This recomputes every number it can from the official play-by-play and the
role cards, marks each one VERIFIED / CORRECTED / UNVERIFIABLE, and writes recall notes that
engines.matchup_recall pulls before the next game involving those teams. Notes stay
provisional_quarantined with numeric weight 0: recall, not a projection change.

    python -m tools.reconcile_research_intake --week 14
"""
from __future__ import annotations

import argparse
import glob
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from engines import defense_role_memory as DRM
from postgame_review.pbp_log import load_season

ROOT = Path(__file__).resolve().parents[1]
LM = ROOT / "research" / "learning_memory"
OUT = LM / "research_intake"


def _roster_pos():
    files = sorted(glob.glob(str(ROOT / "data/historical/nflverse/roster_weekly_2026_*pulled_*.parquet")), key=lambda f: f.rsplit("pulled_", 1)[-1])
    r = pd.read_parquet(files[-1], columns=["gsis_id", "position"]).drop_duplicates("gsis_id")
    return r.set_index("gsis_id").position


def player_line(p, game_id, last):
    x = p[(p.game_id == game_id) & p.play_type.isin(["pass", "run"]) & (p.two_point_attempt.fillna(0) == 0)]
    t = x[x.receiver_player_name.fillna("").str.endswith(last)]
    r = x[x.rusher_player_name.fillna("").str.endswith(last) & (x.play_type == "run")]
    td = x[(x.touchdown == 1) & x.td_player_name.fillna("").str.endswith(last)]
    return {"targets": int(len(t)), "receptions": int(t.complete_pass.sum()), "rec_yards": int(t.receiving_yards.fillna(0).sum()),
            "carries": int(len(r)), "rush_yards": int(r.rushing_yards.fillna(0).sum()), "tds": int(len(td))}


def check(claimed, actual, keys):
    diffs = {k: {"claimed": claimed[k], "official": actual[k]} for k in keys if k in claimed and claimed[k] is not None and claimed[k] != actual[k]}
    return ("VERIFIED" if not diffs else "CORRECTED"), diffs


def saints(p, cards):
    pos = _roster_pos()
    x = p[(p.defteam == "NO") & p.week.between(9, 14) & p.play_type.isin(["pass", "run"]) & (p.two_point_attempt.fillna(0) == 0)]
    x = x.assign(rpos=x.receiver_player_id.map(pos), rupos=x.rusher_player_id.map(pos))
    n = x.game_id.nunique()
    rush = x[(x.play_type == "run") & (x.rupos == "RB")].rushing_yards.sum()
    rec = x[x.rpos == "RB"].receiving_yards.fillna(0).sum()
    car = x[x.posteam == "CAR"]
    te = x[x.rpos == "TE"].groupby(["week", "posteam", "receiver_player_name"]).receiving_yards.sum().reset_index()
    te_best = te.sort_values("receiving_yards").groupby("week").tail(1).sort_values("week")
    tremble = x[x.receiver_player_name.fillna("").str.endswith("Tremble") & (x.receiving_yards >= 50)]
    card = cards["cards"]["NO"]
    return {
        "window": f"weeks 9-14, {n} games: {sorted(x.game_id.unique())}",
        "rb_rush_per_game": round(rush / n, 1), "rb_rec_per_game": round(rec / n, 1), "rb_combined_per_game": round((rush + rec) / n, 1),
        "conversational_figures": {"rb_rush_per_game": 107.8, "rb_rec_per_game": 36.8, "rb_combined_per_game": 144.7},
        "carolina_share_of_rb_receiving": round(car[car.rpos == "RB"].receiving_yards.fillna(0).sum() / rec, 2),
        "carolina_share_of_rb_rushing": round(car[(car.play_type == "run") & (car.rupos == "RB")].rushing_yards.sum() / rush, 2),
        "best_te_each_game": [f"wk{int(r.week)} {r.posteam} {r.receiver_player_name} {int(r.receiving_yards)}" for _, r in te_best.iterrows()],
        "tremble_58_td_description": tremble.desc.tolist(),
        "tremble_deflection": "UNVERIFIABLE from play-by-play (the official description does not say tipped/deflected); needs film",
        "pregame_wr3_test": {r: card["windows"]["last5"][r] for r in ("WR3", "TE1", "TE2")},
        "wr3_leak_flag": next((f["leak"] for f in card["flags"] if f["role"] == "WR3"), None),
        "top2_vs_rest": {k: card["share_split"][k] for k in ("games_share_shifted_to_rest", "games_top2_squeezed_40", "share_shift_pattern", "of")},
        "top2_vs_rest_games": card["share_split"]["games"],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", type=int, default=14)
    ap.add_argument("--season", type=int, default=2026)
    a = ap.parse_args(argv)
    p = load_season(a.season)
    cards, _roles, _lines = DRM.build(a.season, a.week, pbp=p)
    reinf = json.loads((LM / "week14_reinforcement_20261214.json").read_text())
    intra = json.loads((LM / "week14_intraday_candidates_20261213.json").read_text())
    scores = json.loads((LM / "week14_final_score_intake_20261213.json").read_text())
    sched = pd.read_csv(sorted(glob.glob(str(ROOT / "data/historical/nflverse/games_2026_pulled_*.csv")))[-1])
    wk = sched[sched.week == a.week]
    gid = {f"{r.away_team}_{r.home_team}": r.game_id for _, r in wk.iterrows()}

    score_checks = []
    for k, (aw, hm) in scores["scores"].items():
        r = wk[wk.game_id == gid.get(k)]
        off = (int(r.away_score.iloc[0]), int(r.home_score.iloc[0])) if len(r) and pd.notna(r.away_score.iloc[0]) else None
        score_checks.append({"game": k, "claimed": [aw, hm], "official": off, "status": "VERIFIED" if off == (aw, hm) else "CORRECTED"})

    who = {"Carnell Tate": ("TEN_DET", "Tate"), "Amon-Ra St. Brown": ("TEN_DET", "St. Brown"), "Jameson Williams": ("TEN_DET", "J.Williams"),
           "Gunnar Helm": ("TEN_DET", "Helm"), "Tony Pollard": ("TEN_DET", "Pollard"), "Nico Collins": ("HOU_WAS", "Collins"),
           "Xavier Hutchinson": ("HOU_WAS", "Hutchinson"), "Jaxon Smith-Njigba": ("NYG_SEA", "Smith-Njigba")}
    grades = []
    for g in reinf["verified_grades"]:
        k, last = who[g["player"]]
        act = player_line(p, gid[k], last)
        claimed = {"targets": g.get("targets"), "receptions": g.get("receptions") or g.get("actual_receptions"),
                   "rec_yards": g.get("actual_rec_yards") or g.get("rec_yards") or g.get("rec"), "rush_yards": g.get("rush"),
                   "tds": g.get("td") or g.get("total_td")}
        status, diffs = check(claimed, act, ["targets", "receptions", "rec_yards", "rush_yards", "tds"])
        grades.append({"player": g["player"], "game_id": gid[k], "status": status, "differences": diffs, "official": act,
                       "forecast": {kk: v for kk, v in g.items() if kk.startswith("forecast")},
                       "forecast_authenticated": False, "forecast_note": "conversational forecast; not a frozen native engine forecast, so not eligible for formal grading"})

    sx = saints(p, cards)
    s_ok = all(abs(sx[k] - sx["conversational_figures"][k]) < 0.15 for k in ("rb_rush_per_game", "rb_rec_per_game", "rb_combined_per_game"))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    notes = [
        {"id": "NO-DEF-2026-W14-01", "teams": ["NO"], "status": "provisional_quarantined", "numeric_weight": 0,
         "claim": "Saints give production to the third receiving option (WR3s) because they focus on the top two receivers",
         "verified_finding": (f"By PREGAME role, NO's WR3s were under their own average in all of the last 5 games (WR3 leak flag {sx['wr3_leak_flag']}). "
                              f"What holds: NO held the opponent's top-2 WRs 40+ yds under norm in {sx['top2_vs_rest']['games_top2_squeezed_40']}/{sx['top2_vs_rest']['of']} "
                              f"and moved receiving share 10+ pts to everyone else (TEs, RBs, WR3+) in {sx['top2_vs_rest']['games_share_shifted_to_rest']}/{sx['top2_vs_rest']['of']} (wk10-12). "
                              "The beneficiaries were mostly TEs and RBs (Tremble twice, Hubbard, Endries, Fannin), not depth-chart WR3s. GB (wk13) and CAR (wk14) top-2 WRs beat their norms, so the squeeze broke in the last two games."),
         "caveats": "Small sample (5-6 games). Carolina appears twice. Tremble's 58-yd TD is in the 87; deflection cannot be confirmed without film.",
         "applicability": "Recall when NO faces an offense whose TE1/RB1 is a real receiving option; check the opponent's top-2 WR quality.",
         "exclusions": "Do not apply to a named WR3 just because he is WR3.", "source": "PR 291 + reconcile_research_intake", "available_at": now},
        {"id": "NO-DEF-2026-W14-02", "teams": ["NO", "CAR"], "status": "provisional_quarantined", "numeric_weight": 0,
         "claim": "Saints allow big dual-threat RB production (107.8 rush + 36.8 rec = 144.7 per game, W9-14)",
         "verified_finding": f"Official play-by-play {'matches' if s_ok else 'differs'}: {sx['rb_rush_per_game']} + {sx['rb_rec_per_game']} = {sx['rb_combined_per_game']} per game. Carolina made {sx['carolina_share_of_rb_receiving']:.0%} of the RB receiving and {sx['carolina_share_of_rb_rushing']:.0%} of the RB rushing.",
         "caveats": "Carolina-heavy: Hubbard 172+80 combined in wk10 and 174+21 in wk14. Transfer only to backs used like Hubbard (high carry share + real target share).",
         "applicability": "RB1 with 60%+ team carries and 8%+ target share.", "exclusions": "Committee backs; pass-game-only backs.",
         "source": "PR 291 + reconcile_research_intake", "available_at": now},
        *[{"id": l["id"], "teams": sorted({t for g in sched[sched.week == a.week].game_id for t in g.split('_')[2:] if t in l["evidence"]}),
           "status": "provisional_quarantined", "numeric_weight": 0, "claim": f"{l['mechanism']}: {l['evidence']}",
           "verified_finding": "see the game breakdown for this game (research/game_reviews/2026_wk14/*.breakdown.md), built from the official play-by-play",
           "caveats": l.get("source", ""), "applicability": l.get("recall", ""), "source": "PR 290", "available_at": now}
          for l in intra["lessons"]],
    ]
    doc = {"schema": "research_intake_reconciled_v1", "season": a.season, "week": a.week, "reconciled_at": now,
           "inputs": ["research/learning_memory/week14_final_score_intake_20261213.json (PR 290)",
                      "research/learning_memory/week14_intraday_candidates_20261213.json (PR 290)",
                      "research/learning_memory/week14_reinforcement_20261214.json (PR 291)"],
           "score_checks": score_checks, "player_checks": grades, "saints": sx, "notes": notes,
           "incentives": {**reinf["incentives"], "status": "research only; contract sources not archived; no causal claim"},
           "native_ledger": "not appended: the native ledger only takes pre-registered signals with a holdout gate; these stay as recalled research notes"}
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"week{a.week:02d}_{a.season}.json"
    out.write_text(json.dumps(doc, indent=1, default=str) + "\n")
    print(f"scores: {sum(s['status'] == 'VERIFIED' for s in score_checks)}/{len(score_checks)} verified; "
          f"players: {sum(g['status'] == 'VERIFIED' for g in grades)}/{len(grades)} verified; Saints RB figures {'match' if s_ok else 'differ'}; {len(notes)} recall notes -> {out.relative_to(ROOT)}")
    for g in grades:
        if g["differences"]:
            print(f"  {g['player']}: {g['differences']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
