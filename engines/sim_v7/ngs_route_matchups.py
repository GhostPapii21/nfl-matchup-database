"""Receiver depth/route-to-defender matchup research with strict evidence tiers.

The licensed NGS route-recognition + defender-assignment event stream is NOT
in the repository. Public NGS weekly receiving records provide separation,
cushion, aDOT and targeted air-yard share, not route type by play or defender.
Therefore no left/right CB matchups or route-type advantages are invented.
"""
from __future__ import annotations
from pathlib import Path
import math
import json
import pandas as pd

NGS="data/ngs/nflverse_ngs_raw/ngs_receiving.csv.gz"
def _flt(x):
    try:
        y=float(x);return round(y,3) if math.isfinite(y) else None
    except (TypeError,ValueError):return None

def build(board,repo_root=None):
    root=Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
    from engines import source_discovery as SD
    ngs_rel=SD.ngs_path("receiving", repo=root)
    data=pd.read_parquet(root/ngs_rel) if str(ngs_rel).endswith(".parquet") else pd.read_csv(root/ngs_rel,low_memory=False)
    game=board["game"]
    season=int(game["season"]);week=int(game["week"])
    data=data[(data.season==season)&(data.week>0)&(data.week<week)]
    out={"schema":"sim-v73-ngs-route-defender-audit/1","game_id":game["game_id"],
         "source":ngs_rel,"source_tier":"PUBLIC_NGS_WEEKLY_RECEIVING_AGGREGATES",
         "measured_route_types_available":False,
         "measured_alignment_by_receiver_available":False,
         "measured_receiver_defender_assignments_available":False,
         "ngs_public_max_week":int(data.week.max()) if len(data) else None,
         "teams":{},
         "note":"Defender values are aggregate target allowances; assignment probabilities and left/slot/right exposure cannot be calculated without charted routes, alignments and verified coverage responsibility."}
    reviewed_path=root/"data"/"scouting"/"reviewed_matchups"/f"{game['game_id']}.json"
    reviewed=json.loads(reviewed_path.read_text()) if reviewed_path.is_file() else {}
    if reviewed and reviewed.get("game_id")!=game["game_id"]:
        raise ValueError("cross-game reviewed scouting is prohibited")
    all_reviews=([reviewed] if reviewed else []) + list(reviewed.get("additional_receiver_matchups") or [])
    out["reviewed_matchup_source"]=reviewed.get("source_url") or None
    out["reviewed_matchup_role_source"]=(reviewed.get("role_provenance") or {}).get("fortyniners_depth_chart_url")
    for side in (board.get("sides") or {}).values():
        team=side.get("offense");opponent=side.get("defense")
        if not team or not opponent:continue
        coverage=side.get("coverage_profile") or {}
        covs=side.get("defenders",{}).get("coverage",[])
        candidates=sorted(
            [{"player":x.get("player"),"position":x.get("position"),
              "targets_allowed":x.get("targets"),"yards_per_target":_flt(x.get("yards_per_target")),
              "td_allowed":x.get("td_allowed"),"field_side":"UNKNOWN",
              "matchup_assignment_status":"NOT_CHARTED"}
              for x in covs if x.get("position") in ("CB","S") and x.get("targets",0)>=10],
            key=lambda v: v["yards_per_target"] if v["yards_per_target"] is not None else -1,
            reverse=True)
        receivers=[]
        for rec in (side.get("roles") or {}).get("receivers",[]):
            name=rec.get("full_name") or rec.get("player")
            pid=rec.get("player_id")
            observed=data[data.player_gsis_id.astype(str)==str(pid)] if pid else data.iloc[:0]
            recent=observed.sort_values("week").tail(5)
            def weighted(col):
                w=recent["targets"].fillna(0).clip(lower=0)
                vals=recent[col]
                m=vals.notna()&(w>0)
                if not m.any():return None
                return _flt((vals[m]*w[m]).sum()/w[m].sum())
            adot=weighted("avg_intended_air_yards")
            sep=weighted("avg_separation")
            cush=weighted("avg_cushion")
            air=weighted("percent_share_of_intended_air_yards")
            depth=("SHORT_0_7_YD_ADOT_PROXY" if adot is not None and adot<8 else
                   "INTERMEDIATE_8_14_YD_ADOT_PROXY" if adot is not None and adot<15 else
                   "DEEP_15_PLUS_ADOT_PROXY" if adot is not None else "UNAVAILABLE")
            # Public PFF projected defender exposure is stronger evidence than
            # generic target allowances, but remains a forecast, not tracked
            # player-v-player responsibility or exact route-family charting.
            matchup_review=next((x for x in all_reviews
                  if str(pid)==str(x.get("receiver_gsis")) and opponent==x.get("opponent")), {})
            receivers.append({
              "player":name,"player_id":pid,
              "projected_defender_exposure":{
                  "status":"PUBLIC_PFF_PROJECTED_COVERAGE_SNAPS_NOT_CONFIRMED"
                  if matchup_review else "UNAVAILABLE",
                  "source_url":matchup_review.get("source_url"),
                  "defenders":matchup_review.get("pff_projected_coverage_snaps",[]),
                  "defender_position_group_exposure":matchup_review.get("pff_projected_coverage_group_snaps",[]),
                  "historical_specific_defender":matchup_review.get("pff_historical_targeted_matchup"),
                  "pff_zone_insight":matchup_review.get("pff_zone_insight"),
                  "pff_independent_yard_projection":(matchup_review.get("pff_projection") or {}).get("rec_yards"),
                  "pff_matchup_label":matchup_review.get("pff_matchup_label"),
                  "not_play_level_verified":True
              },
              "ngs_weeks_available":int(recent.week.nunique()),
              "last_ngs_week":int(recent.week.max()) if len(recent) else None,
              "ngs_target_sample":int(recent.targets.sum()) if len(recent) else 0,
              "ngs_avg_intended_air_yards_last5":adot,
              "ngs_avg_separation_yards_last5":sep,
              "ngs_avg_cushion_yards_last5":cush,
              "ngs_pct_team_intended_air_yards_last5":air,
              "depth_band_proxy_not_route_type":depth,
              "routes_run_by_type":"UNAVAILABLE",
              "slot_outside_alignment":"UNAVAILABLE",
              "cornerback_assignment":"UNAVAILABLE",
              "safety_help_assignment":"UNAVAILABLE",
              "likely_defender_candidates_not_confirmed":candidates[:6],
              "route_based_yards_multiplier":None,
              "matchup_inference":"NOT_ENOUGH_ROUTE_ASSIGNMENT_EVIDENCE",
              "opportunity_targets_last3_pg":_flt(rec.get("targets_last3_pg")),
              "opportunity_target_share":_flt(rec.get("target_share"))
            })
        out["teams"][team]={
          "opponent":opponent,
          "opponent_zone_rate":_flt(coverage.get("zone_rate")),
          "opponent_man_rate":_flt(coverage.get("man_rate")),
          "opponent_pressure_rate":_flt(coverage.get("pressure_rate")),
          "secondary_candidates_unassigned":candidates,
          "receivers":receivers,
          "route_to_defender_matching_status":"MISSING_PLAY_LEVEL_ROUTE_ALIGNMENT_AND_DEFENDER_ASSIGNMENT"
        }
    return out

def markdown(doc):
    lines=["","## Next Gen Stats receiver routes and defensive matchups",
           f"Evidence: {doc['source_tier']}. NGS route-type labels, receiver alignment and play-level defender responsibilities are not available in this source.",
           "The following depth bands are **target aDOT proxies**, not measured slant/cross/go routes. Defenders are candidates, not confirmed coverage assignments.",
           ""]
    for team,s in doc["teams"].items():
        lines.append(f"### {team} receiving vs {s['opponent']} secondary")
        lines.append(f"Opposing zone={s['opponent_zone_rate']} man={s['opponent_man_rate']} pressure={s['opponent_pressure_rate']}.")
        for r in s["receivers"][:8]:
            lines.append(f"- {r['player']}: NGS weeks={r['ngs_weeks_available']}, aDOT={r['ngs_avg_intended_air_yards_last5']} yd, separation={r['ngs_avg_separation_yards_last5']} yd, cushion={r['ngs_avg_cushion_yards_last5']} yd, air-yard share={r['ngs_pct_team_intended_air_yards_last5']}%; depth proxy={r['depth_band_proxy_not_route_type']}; assigned CB/safety=UNAVAILABLE.")
            review=r.get("projected_defender_exposure") or {}
            if review.get("status")=="PUBLIC_PFF_PROJECTED_COVERAGE_SNAPS_NOT_CONFIRMED":
                if review.get("defenders"):
                    lines.append("  - PFF projected matchup coverage snaps (**not verified actual assignments**): "+", ".join(f"{x['defender']} {x['snaps']} ({x['position']})" for x in review["defenders"]))
                if review.get("defender_position_group_exposure"):
                    lines.append("  - PFF projected coverage role snaps (**not individual defender assignment**): "+", ".join(f"{x['position_group']} {x['snaps']}" for x in review["defender_position_group_exposure"]))
                if review.get("pff_independent_yard_projection") is not None:
                    lines.append(f"  - PFF independent receiving-yards estimate: {review['pff_independent_yard_projection']} (not added to our simulation).")
                hist=review.get("historical_specific_defender") or {}
                if hist:lines.append(f"  - PFF matchup history: {hist.get('receiving_yards')} receiving yards / {hist.get('career_receiving_snaps')} career receiving snaps vs {hist.get('defender')}; this is not a future-yard guarantee.")
                lines.append(f"  - PFF source: {review.get('source_url')}")
        lines.append("Secondary allowances, **not confirmed matchups**: "+", ".join(f"{d['player']} ({d['yards_per_target']} YPT over {d['targets_allowed']} targets)" for d in s["secondary_candidates_unassigned"][:5]))
        lines.append("")
    return "\n".join(lines)
