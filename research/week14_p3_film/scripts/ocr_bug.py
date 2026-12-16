
import sys,os,json,base64,subprocess,urllib.request,concurrent.futures as cf
g=sys.argv[1]; vid=f'/tmp/w14p3/vid/2026_14_{g}.mp4'
os.makedirs(f'/tmp/w14p3/bug/{g}',exist_ok=True)
dur=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',vid],capture_output=True,text=True).stdout)
def call(img,prompt,model='gpt-4.1-mini'):
    b=base64.b64encode(open(img,'rb').read()).decode()
    body={"model":model,"temperature":0,"messages":[{"role":"user","content":[{"type":"text","text":prompt},{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+b}}]}],"response_format":{"type":"json_object"}}
    for k in range(3):
        try:
            req=urllib.request.Request("https://api.openai.com/v1/chat/completions",data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
            r=json.load(urllib.request.urlopen(req,timeout=180)); return json.loads(r["choices"][0]["message"]["content"])
        except Exception as e: err=str(e)
    return {"error":err}
P="Each row is the bottom strip of an NFL TV broadcast frame with a red video timestamp at top-left. Read the scorebug if present. Return JSON only: {\"rows\":[{\"t\":\"hh:mm:ss\",\"away_abbr\":str|null,\"away\":int|null,\"home_abbr\":str|null,\"home\":int|null,\"qtr\":\"1|2|3|4|OT\"|null,\"clock\":\"m:ss\"|null,\"down_dist\":str|null}]} one entry per row in order; nulls if no scorebug or unreadable. Do not guess."
def chunk(s):
    out=f'/tmp/w14p3/bug/{g}/c_{s:04d}.jpg'
    vf=f"fps=1,crop=iw:ih*0.2:0:ih*0.795,scale=640:-1,drawtext=text='%{{pts\\:hms\\:{s}}}':x=0:y=0:fontsize=16:fontcolor=red:box=1:boxcolor=white,tile=1x15"
    subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(s),'-t','15','-i',vid,'-vf',vf,'-frames:v','1',out])
    r=call(out,P); return r.get('rows',[]) if isinstance(r,dict) else []
starts=list(range(0,int(dur),15))
with cf.ThreadPoolExecutor(4) as ex: res=list(ex.map(chunk,starts))
rows=[x for r in res for x in r]
json.dump({'game':g,'duration':dur,'rows':rows},open(f'/tmp/w14p3/bug/{g}.json','w'))
print(g,len(rows),sum(1 for x in rows if x.get('clock')))
