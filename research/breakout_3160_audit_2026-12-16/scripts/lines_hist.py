# Walk every commit that touched pregame/direct_lines (all refs) and collect FanDuel main rec/rush yards Over lines
import os
# with their retrieved_utc; keep only retrievals strictly before kickoff.
import subprocess, json, sys, collections
R=os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))
def git(*a): return subprocess.run(['git','-C',R,*a],capture_output=True,text=True).stdout
commits=git('log','--all','--format=%H','--','pregame/direct_lines').split()
seen=set(); rows=[]
for c in commits:
    for line in git('ls-tree','-r',c,'pregame/direct_lines').splitlines():
        meta,path=line.split('\t'); blob=meta.split()[2]
        if not path.endswith('.json') or not path.split('/')[-1][:4]=='2026' or blob in seen: continue
        seen.add(blob)
        try: d=json.loads(git('cat-file','-p',blob))
        except Exception: continue
        if 'rows' not in d: continue
        for r in d['rows']:
            if r.get('book')=='fanduel' and r.get('side')=='Over' and r.get('market') in ('receiving_yards','rushing_yards'):
                rows.append((d['game_id'],r['player'],r['market'],r['line'],d['retrieved_utc'],path))
import pandas as pd
df=pd.DataFrame(rows,columns=['game_id','player','market','line','retrieved_utc','path']).drop_duplicates(['game_id','player','market','line','retrieved_utc'])
df.to_csv('direct_lines_history_2026.csv.gz',index=False)
print(len(seen),'blobs',len(df),'rows'); print(df.assign(week=df.game_id.str[5:7]).groupby('week').game_id.nunique())
