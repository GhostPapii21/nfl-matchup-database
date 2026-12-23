import os,sys,json,glob,collections,re,gzip
import numpy as np, pandas as pd
os.chdir('/workspace/tmp/v732-cal-worktree')
pd.set_option('display.width',220,'display.max_columns',50,'display.max_rows',200)

import subprocess
log=subprocess.run(['git','log','--format=@%H %cI','--name-only','--','pregame/direct_lines/2026_*.json','pregame/direct_lines/sgo'],capture_output=True,text=True).stdout
cur=None; items=[]
for l in log.splitlines():
    if l.startswith('@'): cur=l[1:].split()
    elif l.endswith('.json') and '/raw/' not in l: items.append((cur[0],cur[1],l))
print(len(items), collections.Counter(re.sub(r'2026_\d\d_.*','G',i[2]) for i in items))
p=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
rows=[];ex=None;miss=0
for h,ci,f in items:
    if '2026_' not in f: continue
    p.stdin.write(f'{h}:{f}\n'.encode()); p.stdin.flush(); hd=p.stdout.readline().split()
    if hd[-1]==b'missing': miss+=1; continue
    b=p.stdout.read(int(hd[2])); p.stdout.read(1)
    try: d=json.loads(b)
    except Exception: miss+=1; continue
    ex=ex or d
    for r in d.get('rows',[]):
        if r.get('book') in('fanduel','draftkings','pinnacle','betmgm'): rows.append((os.path.basename(f)[:-5],'sgo' if '/sgo/' in f else 'direct',ci,r.get('retrieved_utc') or r.get('pulled_utc') or d.get('retrieved_utc'),r['book'],r.get('market'),r.get('player'),r.get('side'),r.get('line'),r.get('american'),r.get('alt')))
D=pd.DataFrame(rows,columns='gid src commit pull book market player side line px alt'.split()).drop_duplicates(['gid','pull','book','market','player','side','line']); D['line']=pd.to_numeric(D.line,errors='coerce'); D['px']=pd.to_numeric(D.px,errors='coerce'); D.to_parquet('/tmp/v732/direct_rows.parquet')
print(miss,len(D)); print(D.groupby(['market','book']).size().unstack()); print(D.groupby([D.gid.str[5:7],'src']).gid.nunique()); print(D.side.value_counts().head(12)); print(D.alt.value_counts(dropna=False)); 
