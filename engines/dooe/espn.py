"""Official-final outcomes from ESPN's public game summary JSON, using the SAME counting definitions as
engines.dooe.data (nflverse). Used for LV_CLE (absent from the nflverse pull) and validated on the other nine
Week 12 games against nflverse (see research/dooe_w12/espn_parity.json).

POSTGAME ONLY: nothing here may feed a predictive run.
"""
from __future__ import annotations

import glob
import json
import os
import re

import numpy as np
import pandas as pd

from . import data as D

ESPN_DIR = os.path.join(D.REPO, "data", "historical", "espn")
PASS_T = {"Pass Reception", "Pass Incompletion", "Passing Touchdown", "Pass Interception Return",
          "Interception Return Touchdown", "Pass"}
RUSH_T = {"Rush", "Rushing Touchdown"}
ABBR = {"WSH": "WAS"}


def load(game_id):
    f = glob.glob(os.path.join(ESPN_DIR, f"w12_{game_id[8:]}_espn_*.json"))
    return json.load(open(f[0])) if f else None


def plays(j) -> pd.DataFrame:
    teams = {t["team"]["id"]: ABBR.get(t["team"]["abbreviation"], t["team"]["abbreviation"]) for t in j["boxscore"]["teams"]}
    rows = []
    for di, d in enumerate(j["drives"]["previous"]):
        dteam = teams.get(d["team"]["id"])
        for p in d["plays"]:
            t = p["type"]["text"]
            txt = p.get("text", "")
            low = txt.lower()
            st = p.get("start", {})
            en = p.get("end", {})
            off = teams.get((st.get("team") or {}).get("id"), dteam)
            two = "two-point" in low or "two point" in low
            nplay = t == "Penalty" or ("no play" in low and t not in PASS_T | RUSH_T | {"Sack"})
            spike = "spiked" in low
            kneel = "kneels" in low
            scr = (t in RUSH_T) and ("scrambles" in low)
            sack = t == "Sack" or (" sacked " in low and t not in RUSH_T)
            is_pass = (t in PASS_T) and not spike
            tgt = is_pass and bool(re.search(r"pass (?:short|deep|incomplete)?\s*(?:short|deep)?\s*(?:left|right|middle)? ?(?:intended for|to) ", low)) \
                and "thrown away" not in low
            if is_pass and not tgt and re.search(r"\b(to|intended for) [A-Z]\.", txt):
                tgt = "thrown away" not in low
            des = (t in RUSH_T) and not scr and not kneel
            m = re.search(r"pass (?:short|deep|incomplete short|incomplete deep|incomplete)?\s*(?:left|right|middle)?\s*(?:to|intended for) ([A-Z][a-zA-Z'\.\-]+)", txt)
            rec = m.group(1) if (m and tgt) else None
            rows.append(dict(drive=di, off=off, type=t, text=txt, down=st.get("down"), dist=st.get("distance"),
                             ytg=st.get("yardsToEndzone"), end_down=en.get("down"), end_team=teams.get((en.get("team") or {}).get("id")),
                             yards=p.get("statYardage", 0), two=two, nplay=nplay and not two, spike=spike and not two,
                             kneel=kneel and not two, scr=scr and not two, sack=sack and not two,
                             tgt=tgt and not two and not nplay, untgt=is_pass and not tgt and not two and not nplay,
                             des=des and not two and not nplay, td=t in ("Passing Touchdown", "Rushing Touchdown") and not two,
                             punt=t.startswith("Punt"), fg=t.startswith("Field Goal") or "field goal" in low and t not in PASS_T,
                             rec=rec))
    df = pd.DataFrame(rows)
    df["db"] = df.tgt | df.untgt | df.sack | df.scr
    df["off_play"] = df.db | df.des | df.kneel | df.spike
    return df


def team_counts(j, game_id) -> pd.DataFrame:
    df = plays(j)
    box = {ABBR.get(t["team"]["abbreviation"], t["team"]["abbreviation"]): {s["name"]: s["displayValue"] for s in t["statistics"]}
           for t in j["boxscore"]["teams"]}
    comp = j["header"]["competitions"][0]["competitors"]
    pts = {ABBR.get(c["team"]["abbreviation"], c["team"]["abbreviation"]): float(c["score"]) for c in comp}
    out = []
    for tm, x in df.groupby("off"):
        op = x[x.off_play]
        third = op[op.down == 3]
        conv = ((third.end_down == 1) & (third.end_team == tm)) | third.td
        poss = x[x.off_play | x.punt | x.fg].drive.nunique()
        rz = op[op.ytg <= 20].drive.nunique()
        top = box.get(tm, {}).get("possessionTime", "0:0").split(":")
        out.append(dict(game_id=game_id, posteam=tm, possessions=int(poss), plays=int(len(op)), dropbacks=int(x.db.sum()),
                        targets=int(x.tgt.sum()), pass_att=int((x.tgt | x.untgt | x.spike).sum()), sacks=int(x.sack.sum()),
                        scrambles=int(x.scr.sum()), designed=int(x.des.sum()), kneels=int(x.kneel.sum()),
                        spikes=int(x.spike.sum()), third_att=int(len(third)), third_conv=int(conv.sum()),
                        rz_poss=int(rz), off_td=int((op.td).sum()), top_sec=float(int(top[0]) * 60 + int(top[1])),
                        final_margin=pts.get(tm, np.nan) - sum(v for k, v in pts.items() if k != tm),
                        source="espn_summary"))
    return pd.DataFrame(out)


def player_box(j) -> pd.DataFrame:
    rows = []
    for t in j["boxscore"]["players"]:
        tm = ABBR.get(t["team"]["abbreviation"], t["team"]["abbreviation"])
        for s in t["statistics"]:
            if s["name"] not in ("receiving", "rushing"):
                continue
            for a in s["athletes"]:
                v = dict(zip(s["labels"], a["stats"]))
                rows.append(dict(team=tm, name=a["athlete"]["displayName"], kind=s["name"], **v))
    df = pd.DataFrame(rows)
    rec = df[df.kind == "receiving"].rename(columns={"REC": "rec", "YDS": "rec_yds", "TD": "rec_td", "TGTS": "targets"})
    ru = df[df.kind == "rushing"].rename(columns={"CAR": "car_official", "YDS": "rush_yds_official", "TD": "rush_td"})
    m = pd.merge(rec[["team", "name", "targets", "rec", "rec_yds", "rec_td"]],
                 ru[["team", "name", "car_official", "rush_yds_official", "rush_td"]], on=["team", "name"], how="outer")
    for c in ("targets", "rec", "rec_yds", "rec_td", "car_official", "rush_yds_official", "rush_td"):
        m[c] = pd.to_numeric(m[c], errors="coerce").fillna(0)
    return m
