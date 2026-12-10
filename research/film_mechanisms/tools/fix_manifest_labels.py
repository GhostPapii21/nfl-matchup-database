#!/usr/bin/env python3
"""fix_manifest_labels.py <manifest.csv> <manifest.json>: apply verified label corrections (Dec 10 2026, refs NFL-98).
Adds columns label_fix (what changed + how verified) and label_fixed_at_et. Never deletes or renames assets."""
import csv, json, sys
AT = "2026-12-10 ET"
FV = "frame-verified (4-12 sampled frames, scorebug/teams)"
SM = "schedule-matched (filename date + teams vs nflverse games.csv); not frame-verified"
F = {}
def fx(match, **kw): F[match] = kw
fx("JAX_BAL_r6_film_3xMS3qL2KwY", game_id="2026_08_BAL_BUF", week="8", teams="BAL/BUF", label_fix=f"was 2026_09_JAX_BAL; actually BAL@BUF wk8 highlight (same 1018.1 s length as the BAL_BUF asset); {FV}")
fx("JAX_BAL_r6_film_LJRRMbR4BrE", game_id="2026_07_CIN_BAL", week="7", teams="CIN/BAL", label_fix=f"was 2026_09_JAX_BAL; actually CIN@BAL highlight; {FV}")
fx("JAX_BAL_r6_film_R7zUguz0Aag", game_id="2026_08_IND_JAX", week="8", teams="IND/JAX", label_fix=f"was 2026_09_JAX_BAL; actually IND@JAX wk8 highlight (841.0 s, same as the IND_JAX asset); {FV}")
fx("JAX_BAL_r6_film_WtEBwfTGkyI", game_id="unknown_preseason_PHI_at_BAL", season="unknown", week="preseason", teams="PHI/BAL", label_fix=f"was 2026_09_JAX_BAL; actually a Ravens PRESEASON clip vs Philadelphia (on-screen 'Ravens preseason'); {FV}")
fx("JAX_BAL_r6_film_rxtoNOhAf4o", game_id="unknown_BAL_game", season="unknown", week="unknown", teams="BAL/unknown (burgundy opponent, possibly WAS)", label_fix=f"was 2026_09_JAX_BAL; not JAX@BAL: BAL vs a burgundy-uniform opponent, likely preseason; opponent not confirmed; {FV}")
fx("20261106_Jacksonville_Jaguars_vs_Baltimore_Ravens", label_fix=f"confirmed genuine JAX@BAL wk9 highlight (Prime; JAX 26-3 on scorebug); {FV}")
fx("raw_film_Antonio_Williams_2026-10-11", game_id="2026_05_NYG_WAS", week="5", label_fix=f"was game_id empty/week unknown; {SM}")
fx("raw_film_CeeDee_Lamb_2026-10-26", game_id="2026_07_DAL_PHI", week="7", label_fix=f"was game_id empty; {SM}")
fx("raw_film_Ryan_Flournoy_2026-10-26", game_id="2026_07_DAL_PHI", week="7", label_fix=f"was game_id empty; {SM}")
fx("raw_film_DK_Metcalf_2026-10-01", game_id="2026_04_PIT_CLE", week="4", label_fix=f"was game_id empty; {SM}")
fx("raw_film_Puka_Nacua_2026-10-18", game_id="2026_06_ARI_LA", week="6", label_fix=f"was game_id empty; {SM}")
fx("raw_film_Trey_McBride_2026-10-18", game_id="2026_06_ARI_LA", week="6", label_fix=f"was game_id empty; {SM}")
fx("20261102_Philadelphia_Eagles_vs_Washington", game_id="2026_08_PHI_WAS", week="8", label_fix=f"was game_id empty; upload date 2026-11-02 after PHI@WAS on 2026-11-01; {SM}")
fx("20261206_Cincinatti_Bengals_vs._Cleveland", game_id="2026_13_CIN_CLE", week="13", label_fix=f"was week 1 / no game_id (no wk1 CIN-CLE game exists); {SM}")
fx("20261208_Dallas_Cowboys_vs_Seattle", game_id="2026_13_DAL_SEA", week="13", label_fix=f"was game_id empty; {SM}")
for k in ["film_user_v.mp4"] + [f"film_user_seg_s_00{i}.mp4" for i in range(8)]:
    fx(k, sport="nfl", season="2026", week="4", teams="LA/PHI", game_id="2026_04_LA_PHI", label_fix="was season/teams unknown; LA@PHI 2026 wk4 broadcast, alternate encode of the LA_PHI full game (v.mp4 7147.1 s = same length; s_000 frame-verified: FOX, LA vs PHI). Stored under release tag nfl-2024-2025-film although it is 2026 footage (tag left unchanged)")
for k in ["2025w4_IND_condensed.mp4", "condensed_seg_2025w4_IND_condensed_00", "condensed_seg_2025w4_IND_condensed_01", "condensed_seg_2025w4_IND_condensed_02"]:
    fx(k, game_id="2025_04_IND_LA", teams="IND/LA", label_fix=f"was 'IND (opponent unknown)'; opponent LA (Rams), 2025 wk4 per nflverse schedule; segment 00 {FV}")
fx("rotobot_jax_bal", sport="nfl", season="2026", week="9", teams="JAX/BAL", game_id="2026_09_JAX_BAL", type="gamecast animation (not video film)", label_fix=f"was sport unknown; animated play tracker of JAX@BAL, no broadcast video; {FV}")
fx("loeb-chisea-full.mp4", sport="nfl-analysis", type="analyst screen recording (not game film)", teams="CHI/SEA", label_fix=f"was 'highlight'; screen recording of a stats sheet/notes on CHI@SEA with facecam; no game footage; {FV}")
fx("x-loeb-chisea.mp4", sport="nfl-analysis", teams="CHI/SEA", label_fix="same sha256 as the CHI_SEA 'loeb' clip in nfl-2026-film (duplicate pair); analyst content")
fx("x-hobby-tnf.mp4", sport="nfl-analysis", type="analyst whiteboard preview (not game film)", teams="WAS/NYG", label_fix=f"WAS@NYG TNF whiteboard 'keys to game' preview; {FV}")
fx("x-loeb-tnf.mp4", sport="nfl-analysis", type="analyst whiteboard preview (not game film)", teams="WAS/NYG", label_fix=f"WAS@NYG TNF whiteboard scheme preview; {FV}")
for k, t in [("videos_pros2.mp4", "talking-head betting video"), ("videos_pros5.mp4", "talking-head podcast"), ("videos_pros6.mp4", "talking-head podcast (was labeled condensed)"), ("videos_pros_vice.mp4", "documentary/interview footage"), ("videos_pros3.mp4", "betting-tool screen recording"), ("videos_betaminic_hedgerpro.webm", "betting-software promo screen recording")]:
    fx(k, sport="non-film", type=t, label_fix=f"was 'highlight'/'condensed' with sport unknown; no game footage; {FV}")
fx("film_full_LAR_wk1_SF.mp4", label_fix=f"whole asset is SF@LA wk1 (Melbourne; final SF 27, LA 7 on scorebug). Around 6490-6530 s the broadcast cuts to Melbourne b-roll including ~30-40 s of Australian-rules football; not a separate non-NFL stretch; {FV}")
def apply(rows):
    n = 0
    for r in rows:
        for k, kw in F.items():
            if k in r["asset_name"]:
                for c, v in kw.items(): r[c] = v
                r["label_fixed_at_et"] = AT; n += 1; break
    return n
cpath, jpath = sys.argv[1:3]
rows = list(csv.DictReader(open(cpath))); cols = list(rows[0].keys())
for c in ("label_fix", "label_fixed_at_et"):
    if c not in cols: cols.append(c)
n = apply(rows)
with open(cpath, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for r in rows: w.writerow({c: r.get(c, "") for c in cols})
d = json.load(open(jpath)); nj = apply(d["assets"])
d["label_fixes"] = {"at_et": AT, "rows_changed": nj, "rule": "labels only; no asset deleted or renamed; refs NFL-98"}
json.dump(d, open(jpath, "w"), indent=1)
print("csv rows changed", n, "json rows changed", nj, "rules", len(F))
