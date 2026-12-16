
import json,glob,os,collections
import pandas as pd
os.chdir('/tmp/w14p1/repo')
pbp=pd.read_parquet('/tmp/nfl_grading_cache/play_by_play_2026.parquet')
pbp=pbp[pbp.season_type=='REG']
bp=pd.read_csv('/tmp/w14p1/blueprint_grades.csv')
sup=json.load(open('research/week14_p2_native_grading/supplement.json'))
gs=pd.DataFrame(sup['game_script'])
out={}
def teamrates(df,col,team):
    d=df[(df[col]==team)&(df.play_type.isin(['pass','run']))]
    p=d[d.play_type=='pass']; r=d[d.play_type=='run']
    return dict(plays=len(d),epa=round(d.epa.mean(),3),pass_epa=round(p.epa.mean(),3),rush_epa=round(r.epa.mean(),3),
      expl_pass=int(((p.yards_gained>=20)).sum()),expl_rush=int(((r.yards_gained>=10)).sum()),
      deep_att=int((p.air_yards>=20).sum()),deep_comp_yds=int(p[(p.air_yards>=20)].yards_gained.sum()),
      sacks=int(d.sack.sum()),to=int(d.interception.sum()+d.fumble_lost.sum()),
      ypc=round(r.yards_gained.mean(),2), comp_short_mid=round(p[(p.air_yards<10)].yards_gained.mean(),2))
for f in sorted([x for x in glob.glob('grading/results/2026_14_*.jsonl') if '.research.' not in x]):
    gid=os.path.basename(f)[:-6]; a,h=gid.split('_')[2:]
    L=[json.loads(x) for x in open(f)]
    g={'gid':gid}
    S=json.load(open(f.replace('.jsonl','.summary.json'))); g['final']=S.get('final_score')
    g['team_proj']=[(x['market_type'],x['projection']['value'],x['actual']['value']) for x in L if x['kind']=='team_projection']
    g['team_mkt']=[(x['market_type'],x['side'],x['bet_line']['value'],x.get('result')) for x in L if x['kind']=='team_market']
    fp=[x for x in L if x['kind']=='flagged_prop']
    c=collections.Counter((x['side'],x.get('result')) for x in fp); g['props']={f'{k[0]}:{k[1]}':v for k,v in c.items()}
    pm=collections.defaultdict(lambda:[0,0])
    for x in fp:
        if x.get('result') in('win','loss'): pm[x['market_type']][0 if x['result']=='win' else 1]+=1
    g['props_by_mkt']=dict(pm)
    pp=[(x['player'],x['team'],x['market_type'],x['projection']['value'],x['actual']['value']) for x in L if x['kind']=='player_projection' and x['actual']['value'] is not None and isinstance(x['actual']['value'],(int,float))]
    pp=[p+(round(p[4]-p[3],1),) for p in pp]; pp.sort(key=lambda p:p[5])
    g['pp_over']=pp[:3]; g['pp_under']=pp[-3:]
    b=bp[bp.game_id==gid]; g['bp']=b[b.player_id=='TEAM'][['team','metric','forecast','actual']].values.tolist()[:6]
    bpl=b[b.player_id!='TEAM'].copy(); bpl['e']=bpl.actual-bpl.forecast; bpl=bpl.dropna(subset=['e']).sort_values('e')
    g['bp_pl']=bpl[['player_id','metric','forecast','actual']].head(2).values.tolist()+bpl[['player_id','metric','forecast','actual']].tail(2).values.tolist()
    g['gs']=gs[gs.game_id==gid][['team','metric','forecast','actual']].values.tolist()
    w=pbp[pbp.game_id==gid]
    g['wk14']={t:teamrates(w,'posteam',t) for t in (a,h)}
    prior=pbp[(pbp.week<14)]
    g['off_prior']={t:teamrates(prior,'posteam',t) for t in (a,h)}
    g['def_prior']={t:teamrates(prior,'defteam',t) for t in (a,h)}
    for t in (a,h): 
        n=prior[(prior.posteam==t)].game_id.nunique(); m=prior[(prior.defteam==t)].game_id.nunique()
        for k in('expl_pass','expl_rush','sacks','to','deep_att'):
            g['off_prior'][t][k]=round(g['off_prior'][t][k]/n,2); g['def_prior'][t][k]=round(g['def_prior'][t][k]/m,2)
    ex=w[(w.play_type.isin(['pass','run']))&(((w.play_type=='pass')&(w.yards_gained>=20))|((w.play_type=='run')&(w.yards_gained>=15)))]
    g['expl']=[(r.posteam,int(r.qtr),r.play_type,int(r.yards_gained),r.passer_player_name or r.rusher_player_name,r.receiver_player_name,r.pass_location if r.play_type=='pass' else r.run_location,int(r.air_yards) if r.air_yards==r.air_yards else None, r.run_gap) for r in ex.itertuples()]
    out[gid]=g
json.dump(out,open('/tmp/w14p3/digest.json','w'),default=str)
print(len(out))
