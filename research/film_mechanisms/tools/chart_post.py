#!/usr/bin/env python3
"""Post-process charting CSVs: classify snap visibility from the extracted pre-snap still (HSV turf fraction),
attach manual spot-check results, write charting/CHARTING_SUMMARY.json. Video-derived fields only; no invented values."""
import json, os, glob, cv2, numpy as np, pandas as pd, subprocess
FM='/workspace/rcv-layer/closed_loop/film_mechanisms'
spot=json.load(open(f'{FM}/charting/spotchecks.json')) if os.path.exists(f'{FM}/charting/spotchecks.json') else {}
def turf(p):
    im=cv2.imread(p)
    if im is None: return None
    hsv=cv2.cvtColor(cv2.resize(im,(160,90)),cv2.COLOR_BGR2HSV)
    m=(hsv[...,0]>=30)&(hsv[...,0]<=95)&(hsv[...,1]>=35)&(hsv[...,2]>=40)
    return float(m.mean())
out={'generated_et':subprocess.run(['date','+%Y-%m-%dT%H:%M:%S%z'],capture_output=True,text=True).stdout.strip(),'games':{}}
for f in sorted(glob.glob(f'{FM}/charting/2026_*_plays.csv')):
    g=os.path.basename(f).replace('_plays.csv',''); df=pd.read_csv(f)
    tf=[]; vis=[]
    for _,r in df.iterrows():
        p=f'{FM}/frames_local/charting/{g}/{int(r.play_id)}_pre.jpg'
        if pd.isna(r.video_snap_t_s): tf.append(None); vis.append('not_visible: no scorebug match (commercial/replay/bug hidden or OCR miss)'); continue
        t=turf(p) if os.path.exists(p) else None; tf.append(None if t is None else round(t,3))
        vis.append('snap_wide_view' if (t is not None and t>=0.30) else 'aligned_but_not_field_view (closeup/replay/graphic at snap)')
    df['turf_frac_pre_still']=tf; df['visibility']=vis
    df['formation_video']=np.where(df.visibility=='snap_wide_view','pre-snap LOS frame captured; formation fields from pbp/FTN (not hand-tagged)','not_visible')
    df['shell_video']=np.where(df.visibility=='snap_wide_view','not_visible: broadcast angle, deep safeties generally out of frame','not_visible')
    df.drop(columns=['green_frac_at_snap'],errors='ignore').to_csv(f,index=False)
    sc=df[df.play_type.isin(['run','pass'])]
    out['games'][g]={'pbp_rows':int(len(df)),'scrimmage_run_pass':int(len(sc)),'aligned_scrimmage':int(sc.video_snap_t_s.notna().sum()),
      'snap_wide_view_scrimmage':int((sc.visibility=='snap_wide_view').sum()),'not_visible_scrimmage':int((sc.visibility!='snap_wide_view').sum()),
      'ftn_box_count_scrimmage':int(sc.box_count_ftn.notna().sum()),'personnel':'unknown for all plays (2026 participation not published; not hand-tagged)',
      'coverage_shell':'not charted: not visible on broadcast angle; no 2026 data source','spotcheck':spot.get(g)}
json.dump(out,open(f'{FM}/charting/CHARTING_SUMMARY.json','w'),indent=1)
print(json.dumps(out['games'],indent=0)[:3000])
