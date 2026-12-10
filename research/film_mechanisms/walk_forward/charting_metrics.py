"""Charting-lesson metrics (refs NFL-98). Shadow only. Same definitions for the video-charted baseline and wk14+ grading.
Inputs: nflverse pbp + FTN charting. A play set = scrimmage run/pass, no 2-pt. Pressure = qb_hit or sack (pbp)."""
import pandas as pd
METRICS = {
 "off_run_epa_light_minus_heavy": ("posteam", "run", "n_defense_box<=6", "n_defense_box>=7"),
 "off_dropback_epa_pa_minus_nonpa": ("posteam", "dropback", "is_play_action", "not is_play_action"),
 "off_dropback_epa_clean_minus_pressured": ("posteam", "dropback", "clean", "pressured"),
 "off_epa_motion_minus_nomotion": ("posteam", "all", "is_motion", "not is_motion"),
 "def_run_epa_allowed_light_minus_heavy": ("defteam", "run", "n_defense_box<=6", "n_defense_box>=7"),
 "def_dropback_epa_allowed_blitz_minus_noblitz": ("defteam", "dropback", "n_blitzers>0", "n_blitzers==0"),
}
TOPIC = {"off_run_epa_light_minus_heavy": "b_rb_production", "off_dropback_epa_pa_minus_nonpa": "f_receiving_te",
 "off_dropback_epa_clean_minus_pressured": "e_qb_mechanisms", "off_epa_motion_minus_nomotion": "c_strengths_weaknesses",
 "def_run_epa_allowed_light_minus_heavy": "b_rb_production", "def_dropback_epa_allowed_blitz_minus_noblitz": "d_defense_scheme"}
def prep(pbp, ftn):
    f = ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})[["game_id", "play_id", "n_defense_box", "n_blitzers", "is_play_action", "is_motion"]]
    p = pbp.merge(f, on=["game_id", "play_id"], how="left")
    p = p[((p["pass"] == 1) | (p.rush == 1)) & (p.two_point_attempt != 1) & p.epa.notna()].copy()
    p["pressured"] = ((p.qb_hit == 1) | (p.sack == 1))
    return p
def bucket(d, cond):
    if cond == "n_defense_box<=6": return d[d.n_defense_box.notna() & (d.n_defense_box <= 6) & (d.n_defense_box > 0)]
    if cond == "n_defense_box>=7": return d[d.n_defense_box >= 7]
    if cond == "is_play_action": return d[d.is_play_action == True]
    if cond == "not is_play_action": return d[d.is_play_action == False]
    if cond == "is_motion": return d[d.is_motion == True]
    if cond == "not is_motion": return d[d.is_motion == False]
    if cond == "clean": return d[~d.pressured]
    if cond == "pressured": return d[d.pressured]
    if cond == "n_blitzers>0": return d[d.n_blitzers > 0]
    if cond == "n_blitzers==0": return d[d.n_blitzers == 0]
    raise ValueError(cond)
def team_metric(p, team, metric):
    side, kind, a, b = METRICS[metric]
    d = p[p[side] == team]
    if kind == "run": d = d[d.rush == 1]
    elif kind == "dropback": d = d[d.qb_dropback == 1]
    A, B = bucket(d, a), bucket(d, b)
    return {"n_a": int(len(A)), "n_b": int(len(B)), "epa_a": None if not len(A) else float(A.epa.mean()), "epa_b": None if not len(B) else float(B.epa.mean()),
            "diff": None if (not len(A) or not len(B)) else float(A.epa.mean() - B.epa.mean())}
