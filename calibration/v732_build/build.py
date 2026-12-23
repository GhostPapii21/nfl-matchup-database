import os,sys,json,glob,collections,re,gzip
import numpy as np, pandas as pd
os.chdir('/workspace/tmp/v732-cal-worktree')
pd.set_option('display.width',220,'display.max_columns',50,'display.max_rows',200)

import sys
from multiprocessing import Pool
S='/tmp/ghost6_audit_scripts/'; R='/tmp/ghost6_audit_replay/'; O='/tmp/v732/'
OK=['fanduel','draftkings','pinnacle','betmgm']
imp=lambda a: np.where(np.asarray(a,float)>0,100/(np.asarray(a,float)+100),-np.asarray(a,float)/(100-np.asarray(a,float)))
def nk(n):
    n=re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?','',str(n).lower().replace('.',' ').replace("'",'').replace('-',' ')); t=n.split(); return (t[0][0]+'|'+''.join(t[1:])) if len(t)>1 else n
MM={'receiving_yards':'rec_yds','player_reception_yds':'rec_yds','receptions':'receptions','player_receptions':'receptions','rushing_yards':'rush_yds','player_rush_yds':'rush_yds'}
s26=pd.read_csv([x for x in sorted(glob.glob('data/historical/nflverse/games_2026_pulled_*.csv'))][-1])
sall=pd.concat([pd.read_csv('data/historical/nflverse/games.csv',low_memory=False).query('season==2025'),s26[s26.season==2026]]); sall=sall[sall.game_type=='REG']
NV={'LAR':'LA','WSH':'WAS','JAC':'JAX'}
sall['ko']=pd.to_datetime(sall.gameday+' '+sall.gametime).dt.tz_localize('America/New_York').dt.tz_convert('UTC'); KO=sall.set_index('game_id').ko
# ---------- OOS quotes
D=pd.read_parquet(O+'direct_rows.parquet'); D=D.drop(columns=['src','commit','alt']); D['pull']=pd.to_datetime(D.pull,utc=True,format='ISO8601')
rows=[]
for f in glob.glob('pregame/price_freezes/*/*.json'):
    d=json.load(open(f)); 
    if 'markets' not in d: continue
    day,mt=f.split('/')[2].split('_'); a,h=[NV.get(x,x) for x in mt.split('@')]; g=sall[(sall.away_team==a)&(sall.home_team==h)&(sall.season==2026)]
    if len(g)!=1: print('nogame',f); continue
    gid=g.game_id.iloc[0]
    for mk,v in d['markets'].items():
        if not isinstance(v,dict): continue
        m,_,pl=mk.partition('|')
        for b,x in (v.get('books') or {}).items():
            if b not in OK: continue
            t=x.get('last_update') or d.get('meta',{}).get('pulled_utc')
            pr=x.get('prices') or {}
            for sd,p in pr.items():
                ln=x.get('line'); 
                rows.append((gid,t,b,m,pl or None,sd,ln,p))
F=pd.DataFrame(rows,columns='gid pull book market player side line px'.split()); print('freeze rows',len(F),F.pull.isna().mean()); F['pull']=pd.to_datetime(F.pull,utc=True,format='ISO8601',errors='coerce'); F['line']=pd.to_numeric(F.line,errors='coerce'); F['px']=pd.to_numeric(F.px,errors='coerce')
print(F.groupby('market').gid.nunique()); print(F[F.market=='spread'].head(4).to_string())
Q=pd.concat([D,F]).dropna(subset=['px','pull']); Q=Q[Q.px.abs()>=100]; Q['ko']=Q.gid.map(KO); print('no kickoff',Q[Q.ko.isna()].gid.unique()[:10]); post=(Q.pull>=Q.ko).sum(); print('post-kickoff rows dropped',post); Q=Q[Q.pull<Q.ko]
P=Q[Q.market.isin(['receiving_yards','receptions','rushing_yards'])&Q.side.isin(['Over','Under'])].copy(); P['mk']=P.market.map(MM); P['nk']=P.player.map(nk)
W2=P.pivot_table(index=['gid','ko','book','mk','nk','pull','line'],columns='side',values='px',aggfunc='last').dropna().reset_index(); print('two-sided OOS prop snapshots',len(W2))
W2['po']=imp(W2.Over);W2['pu']=imp(W2.Under);W2['hold']=W2.po+W2.pu-1; W2=W2[W2.hold.between(-.005,.15)]; W2['fair']=W2.po/(W2.po+W2.pu); W2['d']=(W2.fair-.5).abs(); W2=W2.sort_values('d').drop_duplicates(['gid','book','mk','nk','pull']); W2.to_parquet(O+'oos_snaps.parquet')
last=W2.sort_values('pull').drop_duplicates(['gid','book','mk','nk'],keep='last'); last['season']=2026; last['src']='oos'
A=Q[(Q.market=='alt_rushing_yards')&(Q.side=='Over')&(Q.book=='fanduel')].copy(); A['nk']=A.player.map(nk); A=A[A.pull==A.groupby(['gid','nk']).pull.transform('max')].drop_duplicates(['gid','nk','line']); A['po']=imp(A.px); A['season']=2026; A.to_parquet(O+'oos_alt.parquet'); print('alt rush rungs',len(A),A.gid.nunique())
G=Q[Q.market.isin(['spread','total','h1_moneyline','moneyline'])].copy(); G.to_parquet(O+'oos_game.parquet'); print(G.groupby(['market','book']).gid.nunique().unstack())
# ---------- DEV quotes
o=pd.read_csv('data/historical/odds_canonical/ghost6_inventory/sportsbook_latest_verified_pregame.csv.gz',low_memory=False); o=o[o.bookmaker.isin(OK)&(o.period=='FT')&o.selection.isin(['Over','Under'])]; o['px']=pd.to_numeric(o.price,errors='coerce'); o['nk']=o.player.map(nk); print(o.odds_format.value_counts().to_dict(),o.pregame_status.value_counts().to_dict())
al=o[o.market=='player_rush_yds_alternate']; print('dev alt sides',al.selection.value_counts().to_dict()); al=al[al.selection=='Over'].copy(); al['po']=imp(al.px); al=al.rename(columns={'game_id':'gid','bookmaker':'book'})[['gid','season','book','nk','line','px','po']].astype({'line':float}).drop_duplicates(['gid','book','nk','line']); al.to_parquet(O+'dev_alt.parquet')
o['mk']=o.market.map(MM); w=o.dropna(subset=['mk']).assign(line=lambda x:x.line.astype(float)).pivot_table(index=['game_id','bookmaker','mk','nk','line'],columns='selection',values='px',aggfunc='last').dropna().reset_index().rename(columns={'game_id':'gid','bookmaker':'book'}); w['season']=2026; w['src']='dev26'
v=pd.read_csv('/workspace/data_vault/FD_PROPS_HIST_2024_2025/fanduel_props_2024_2025.csv'); v=v[(v.season==2025)&v.market.isin(MM)&(pd.to_datetime(v.snapshot_time)<pd.to_datetime(v.kickoff))].copy(); v['mk']=v.market.map(MM); v['nk']=v.player.map(nk)
full={}; 
import csv
tm=json.load(open('/dev/null')) if False else None
N='ARI Arizona Cardinals;ATL Atlanta Falcons;BAL Baltimore Ravens;BUF Buffalo Bills;CAR Carolina Panthers;CHI Chicago Bears;CIN Cincinnati Bengals;CLE Cleveland Browns;DAL Dallas Cowboys;DEN Denver Broncos;DET Detroit Lions;GB Green Bay Packers;HOU Houston Texans;IND Indianapolis Colts;JAX Jacksonville Jaguars;KC Kansas City Chiefs;LA Los Angeles Rams;LAC Los Angeles Chargers;LV Las Vegas Raiders;MIA Miami Dolphins;MIN Minnesota Vikings;NE New England Patriots;NO New Orleans Saints;NYG New York Giants;NYJ New York Jets;PHI Philadelphia Eagles;PIT Pittsburgh Steelers;SEA Seattle Seahawks;SF San Francisco 49ers;TB Tampa Bay Buccaneers;TEN Tennessee Titans;WAS Washington Commanders'
full={x.split(' ',1)[1]:x.split(' ',1)[0] for x in N.split(';')}; json.dump(full,open(O+'teams.json','w'))
v['gid']=[f"2025_{int(k):02d}_{full[g.split(' @ ')[0]]}_{full[g.split(' @ ')[1]]}" for k,g in zip(v.week,v.game)]; print('2025 FD unmatched gid',(~v.gid.isin(KO.index)).mean())
v=v.rename(columns={'over_price':'Over','under_price':'Under'}); v['book']='fanduel'; v['src']='dev25'; v=v.dropna(subset=['Over','Under'])
dev=pd.concat([w,v[['gid','book','mk','nk','line','Over','Under','season','src']]]); dev['po']=imp(dev.Over);dev['pu']=imp(dev.Under);dev['hold']=dev.po+dev.pu-1; dev=dev[dev.hold.between(-.005,.15)]; dev['fair']=dev.po/(dev.po+dev.pu); dev['d']=(dev.fair-.5).abs(); dev=dev.sort_values('d').drop_duplicates(['gid','book','mk','nk'])
Z=pd.concat([dev,last]).reset_index(drop=True); Z['week']=Z.gid.str[5:7].astype(int); Z.to_parquet(O+'quotes.parquet'); print(Z.groupby(['src','mk','book']).gid.agg(['size','nunique']).unstack())
print('OOS age h', ((last.ko-last.pull).dt.total_seconds()/3600).describe().round(2).to_dict(), last.gid.str[5:7].value_counts().to_dict())
