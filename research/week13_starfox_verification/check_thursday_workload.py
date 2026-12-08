from pathlib import Path
import argparse, json, sys
ap=argparse.ArgumentParser(); ap.add_argument("--results",type=Path,required=True); root=ap.parse_args().results
cases=['S0_engine_default','S1_walker_full','S2_walker_V_median','S3_walker_V_p25']
game='2026_13_KC_LA'; pid='00-0038134'
rows={}
for case in cases:
 paths={'mc':f'sim_v7/{game}.sim_v7.json','gr':f'sim_v7/{game}.sim_v7.json','sp':f'sp/{game}.sp.json',
        'V3_dynamic':f'dooe/{game}.dooe.json','V4_full':f'dooe/{game}.dooe.json'}
 rows[case]={}
 for method,rel in paths.items():
  d=json.loads((root/case/rel).read_text())
  key='unconditional_records' if method in ('mc','gr') else 'records'
  rr=[r for r in d[key] if r.get('method')==method and r.get('player_id')==pid and
      r.get('scenario')=='unconditional' and r.get('market')=='rush_att' and r.get('mode','matchup')=='matchup']
  assert len(rr)==1, (case,method,len(rr))
  rows[case][method]=round(rr[0]['distribution']['mean'],4)
checks={m:rows[cases[1]][m]>rows[cases[2]][m]>rows[cases[3]][m] for m in paths}
print(json.dumps({'metric':'Walker mean rush attempts, within-case unconditional research distributions',
                  'reported_methods':rows,'full_gt_median_gt_limited':checks,
                  'bias_is_independent':False,'projection_ready':False},indent=2))
sys.exit(0 if all(checks.values()) else 1)
