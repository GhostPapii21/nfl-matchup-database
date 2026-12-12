"""Injury-status layer for the 2024-25 FanDuel receiving props (hist_rows.csv from hist_build.py).

For each prop: the player's own final injury-report entry that week (game status Q/D, final practice status, injury
type), his season-to-date baselines (targets, target share, snap share) from games before that week, and the team's
"key receiver out" flag (a WR/TE with >= 20% season target share listed Out/Doubtful, or not active with no listing is
NOT counted: only official Out/Doubtful). Output: injury_rows.csv.

Limitation: nflverse injuries hold one row per player-week (the final report), so the Wed-Thu-Fri practice trend is
reduced to the last practice status.
"""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NV = ROOT / "data/historical/nflverse"
def norm(s): return " ".join(str(s).lower().replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())

def itype(s):
    s = str(s).lower()
    for k, v in (("hamstring", "hamstring"), ("ankle", "ankle"), ("knee", "knee"), ("groin", "groin/hip"), ("hip", "groin/hip"),
                 ("concussion", "concussion"), ("back", "back"), ("shoulder", "upper body"), ("wrist", "upper body"), ("hand", "upper body"),
                 ("finger", "upper body"), ("elbow", "upper body"), ("thumb", "upper body"), ("ribs", "upper body"), ("chest", "upper body"),
                 ("foot", "foot/toe"), ("toe", "foot/toe"), ("calf", "calf/quad"), ("quad", "calf/quad"), ("illness", "illness"),
                 ("rest", "rest/personal"), ("personal", "rest/personal")):
        if k in s: return v
    return "other" if s not in ("nan", "none", "") else None

def main():
    h = pd.read_csv(HERE / "hist_rows.csv")
    h = h[h.player_id.notna()].copy()

    inj = pd.concat([pd.read_parquet(NV / "injuries/injuries_2024_pulled_20261113T0717Z.parquet"), pd.read_parquet(NV / "injuries_2025.parquet")])
    inj = inj[inj.game_type == "REG"].drop_duplicates(["season", "week", "gsis_id"], keep="last")
    inj["inj_type"] = inj.report_primary_injury.fillna(inj.practice_primary_injury).map(itype)
    inj["prac"] = inj.practice_status.map({"Full Participation in Practice": "FP", "Limited Participation in Practice": "LP",
                                           "Did Not Participate In Practice": "DNP"})
    inj = inj.rename(columns={"gsis_id": "player_id", "report_status": "game_status"})
    h = h.merge(inj[["season", "week", "player_id", "game_status", "prac", "inj_type"]], on=["season", "week", "player_id"], how="left")

    # weekly stats + team targets -> target share; snap share by name/team
    st = pd.concat([pd.read_parquet(NV / f"stats_player_week_{y}.parquet") for y in (2024, 2025)])
    st = st[st.season_type == "REG"]
    tt = st.groupby(["season", "week", "team"]).targets.sum().rename("team_tgt")
    st = st.join(tt, on=["season", "week", "team"]); st["tshare"] = st.targets / st.team_tgt
    sn = pd.concat([pd.read_parquet(NV / "snap_counts_2024.parquet"), pd.read_parquet(NV / "snaps_2025.parquet")])
    sn = sn[sn.game_type == "REG"]; sn["nm"] = sn.player.map(norm)
    st["nm"] = st.player_display_name.map(norm)
    st = st.merge(sn[["season", "week", "team", "nm", "offense_pct"]], on=["season", "week", "team", "nm"], how="left")
    st = st.sort_values(["player_id", "season", "week"])
    g = st.groupby(["player_id", "season"])
    for c in ("targets", "tshare", "offense_pct"):
        st[f"base_{c}"] = g[c].transform(lambda x: x.shift().expanding().mean())
    cols = ["season", "week", "player_id", "team", "position", "targets", "tshare", "offense_pct", "base_targets", "base_tshare", "base_offense_pct"]
    h = h.merge(st[cols].rename(columns={"targets": "act_targets"}), on=["season", "week", "player_id"], how="left")

    # key receiver out on the same team: season-to-date share >= .20 (weeks before), listed Out or Doubtful this week
    share = st[st.position.isin(["WR", "TE"])][["season", "week", "player_id", "team", "base_tshare"]]
    # carry each player's latest pre-week share forward to the weeks he is listed
    inj_od = inj[inj.game_status.isin(["Out", "Doubtful"])][["season", "week", "player_id", "team"]]
    last = st[st.position.isin(["WR", "TE"])].groupby(["player_id", "season"]).apply(
        lambda x: x[["week", "tshare"]].assign(cum=x.tshare.expanding().mean())[["week", "cum"]]).reset_index()
    def pre_share(r):
        x = last[(last.player_id == r.player_id) & (last.season == r.season) & (last.week < r.week)]
        return x.cum.iloc[-1] if len(x) and x.week.count() >= 3 else np.nan
    inj_od["out_share"] = [pre_share(r) for r in inj_od.itertuples()]
    key = inj_od[inj_od.out_share >= 0.20]
    ko = key.groupby(["season", "week", "team"]).agg(key_out_n=("player_id", "size"), key_out_share=("out_share", "sum")).reset_index()
    h = h.merge(ko, on=["season", "week", "team"], how="left").fillna({"key_out_n": 0, "key_out_share": 0})
    h.loc[h.player_id.isin(key.player_id) & (h.key_out_n > 0), "self_listed_key"] = True
    h.to_csv(HERE / "injury_rows.csv", index=False)
    print(len(h), "props;", h.game_status.value_counts(dropna=False).to_dict(), "; prac", h.prac.value_counts().to_dict(),
          "; teammate key out", int((h.key_out_n > 0).sum()))

if __name__ == "__main__":
    main()
