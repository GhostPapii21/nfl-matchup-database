#!/usr/bin/env python3
"""Build numbered contact sheets of pre-snap stills for visual tagging (box only, never committed).
usage: chart_sheets.py GAME_ID [filter]  filter: 3rd4th (default) | all"""
import sys, cv2, numpy as np, pandas as pd, os
FM='/workspace/rcv-layer/closed_loop/film_mechanisms'
g=sys.argv[1]; flt=sys.argv[2] if len(sys.argv)>2 else '3rd4th'
df=pd.read_csv(f'{FM}/charting/{g}_plays.csv')
d=df[df.play_type.isin(['run','pass']) & df.video_snap_t_s.notna()]
if flt=='3rd4th': d=d[d.down.isin([3,4])]
out=f'{FM}/frames_local/charting/{g}/sheets'; os.makedirs(out,exist_ok=True)
W,H=400,225; C=4; R=3; k=0
items=[]
for _,r in d.iterrows():
    p=f'{FM}/frames_local/charting/{g}/{int(r.play_id)}_pre.jpg'
    if os.path.exists(p): items.append((int(r.play_id),p,f"{int(r.play_id)} Q{r.qtr} {r.time} {int(r.down)}&{int(r.ydstogo)} {r.posteam}"))
for s in range(0,len(items),C*R):
    sheet=np.zeros((R*(H+18),C*W,3),np.uint8)
    for j,(pid,p,lab) in enumerate(items[s:s+C*R]):
        im=cv2.resize(cv2.imread(p),(W,H)); y=(j//C)*(H+18); x=(j%C)*W
        sheet[y+18:y+18+H,x:x+W]=im
        cv2.putText(sheet,lab,(x+3,y+13),cv2.FONT_HERSHEY_SIMPLEX,0.42,(255,255,255),1)
    cv2.imwrite(f'{out}/sheet_{s//(C*R):02d}.jpg',sheet,[cv2.IMWRITE_JPEG_QUALITY,80]); k+=1
print(len(items),'plays',k,'sheets',out)
