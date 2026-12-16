
import sys,os,json,re,base64,subprocess,urllib.request,concurrent.futures as cf
import pandas as pd
g=sys.argv[1]; do_read=len(sys.argv)<3 or sys.argv[2]!='noread'
vid=f'/tmp/w14p3/vid/2026_14_{g}.mp4'
B=json.load(open(f'/tmp/w14p3/bug/{g}.json'))
p=pd.read_parquet('/tmp/nfl_grading_cache/play_by_play_2026.parquet')
w=p[(p.game_id==f'2026_14_{g}')&(p.play_type.isin(['pass','run']))].copy()
def sec(s):
    try: m,ss=str(s).split(':'); return int(m)*60+int(ss)
    except: return None
w['ts']=w.time.map(sec)
def dd(s):
    if not s: return None
    m=re.match(r'(\d)\w*\s*&\s*(\w+)',s)
    if not m: return None
    d=int(m.group(1)); y=m.group(2); return (d, None if not y.isdigit() else int(y))
assign=[]
for r in B['rows']:
    t=sec(r['t'][3:]) if r.get('t') else None
    q=r.get('qtr'); c=sec(r.get('clock')) if r.get('clock') else None
    if t is None or not q or c is None or not str(q).isdigit(): continue
    cand=w[(w.qtr==int(q))&(w.ts-c>=0)&(w.ts-c<=12)]
    D=dd(r.get('down_dist'))
    if D: 
        c2=cand[(cand.down==D[0])&((cand.ydstogo==D[1]) if D[1] is not None else (cand.goal_to_go==1))]
        if len(c2): cand=c2
        else: continue
    if not len(cand): continue
    best=cand.iloc[(cand.ts-c).abs().argsort()].iloc[0]
    assign.append((t,int(best.play_id),c==best.ts))
clips={}
for t,pid,pre in assign:
    c=clips.setdefault(pid,{'t0':t,'t1':t,'pre':[]})
    if t-c['t1']>3: continue  # keep first contiguous segment
    c['t1']=t
    if pre: c['pre'].append(t)
out=[]
for pid,c in clips.items():
    r=w[w.play_id==pid].iloc[0]
    snap=(max(c['pre'])+1) if c['pre'] else c['t0']
    out.append(dict(game_id=f'2026_14_{g}',play_id=pid,qtr=int(r.qtr),clock=r.time,posteam=r.posteam,defteam=r.defteam,down=None if r.down!=r.down else int(r.down),ydstogo=None if r.ydstogo!=r.ydstogo else int(r.ydstogo),play_type=r.play_type,yards=int(r.yards_gained),desc=str(r.desc)[:220],clip_t0=c['t0'],clip_t1=c['t1'],snap_t_est=snap,presnap_seen=bool(c['pre']),
      key=bool(abs(r.yards_gained)>=15 or r.touchdown==1 or r.interception==1 or r.sack==1 or r.fumble_lost==1 or (r.down in(3,4) and r.play_type=='pass'))))
def call(img,prompt,model='gpt-4.1'):
    b=base64.b64encode(open(img,'rb').read()).decode()
    body={"model":model,"temperature":0,"messages":[{"role":"user","content":[{"type":"text","text":prompt},{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+b,"detail":"high"}}]}],"response_format":{"type":"json_object"}}
    err=''
    for k in range(3):
        try:
            req=urllib.request.Request("https://api.openai.com/v1/chat/completions",data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
            r=json.load(urllib.request.urlopen(req,timeout=180)); return json.loads(r["choices"][0]["message"]["content"])
        except Exception as e: err=str(e)
    return {"error":err}
Q="""You are charting NFL broadcast film from three stacked frames of one play from an official highlight reel (top: just before the snap; middle: ~1.5s after the snap; bottom: ~3s after). Offense: {pos}. Defense: {de}. Official play-by-play (context only, NOT visual evidence): "{desc}".
Report ONLY what is visible in the frames. If something is out of frame or ambiguous, use "unclear" or null. Never fill a visual field from the play-by-play. Return JSON only with keys:
{{"frames_show_this_play":"yes|no|unclear","camera":"high_sideline|end_zone|tight|replay_angle|non_play","offense":{{"alignment":"shotgun|pistol|under_center|unclear","receivers_left":int|null,"receivers_right":int|null,"backs_in_backfield":int|null,"motion_visible":"yes|no|unclear"}},"defense":{{"box_defenders":int|null,"deep_safeties_visible":int|null,"deep_area_fully_in_frame":true|false,"shell":"one_high|two_high|zero|unclear","press_corners_visible":int|null}},"rush":{{"rushers":int|null,"extra_rusher_or_blitz":"yes|no|unclear","pressure_on_qb_by_bottom_frames":"yes|no|unclear"}},"target_or_run":{{"ball_area":"left|middle|right|unclear","receiver_separation":"open|tight|contested|not_visible","run_lane":"string or unclear"}},"visible_mechanism":"<=35 words, only visible facts","confidence":0.0-1.0,"limitations":"<=25 words"}}"""
def read(o):
    s=o['snap_t_est']; img=f"/tmp/w14p3/tgt/{g}_{o['play_id']}.jpg"
    fr=[]
    for k,dt in enumerate((-1.0,1.5,3.0)):
        f=f'/tmp/w14p3/tgt/{g}_{o["play_id"]}_{k}.jpg'
        subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(max(0,s+dt)),'-i',vid,'-frames:v','1','-vf','scale=960:-2',f]); fr.append(f)
    subprocess.run(['ffmpeg','-y','-loglevel','error']+sum([['-i',f] for f in fr],[])+['-filter_complex','vstack=inputs=3',img])
    for f in fr: os.remove(f)
    o['frames_t']=[round(s-1,1),round(s+1.5,1),round(s+3,1)]
    o['vision']=call(img,Q.format(pos=o['posteam'],de=o['defteam'],desc=o['desc'].replace('"',"'")))
    return o
if do_read:
    keys=[o for o in out if o['key']]
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(read,keys))
json.dump(out,open(f'/tmp/w14p3/bug/{g}_plays.json','w'),default=str)
print(g,'clips',len(out),'key',sum(o['key'] for o in out),'presnap',sum(o['presnap_seen'] for o in out))
