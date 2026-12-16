
import json,glob,os,csv,hashlib,subprocess
R='/tmp/w14p1/repo/research/week14_p3_film'; os.makedirs(R,exist_ok=True)
G=['ATL_CLE','BUF_GB','CHI_MIA','DEN_NYJ','HOU_WAS','IND_PHI','KC_CIN','LAC_LV','LA_SF','MIN_NE','NO_CAR','NYG_SEA','PIT_JAX','TB_BAL','TEN_DET']
SLUG={l.split()[4]:l.split()[5] for l in open('/tmp/w14p3/run_all.sh') if 'grab.py' in l}
SLUG['2026_14_NO_CAR']='https://www.nfl.com/videos/saints-vs-panthers-highlights-week-14'; SLUG['2026_14_CHI_MIA']='https://www.nfl.com/videos/bears-vs-dolphins-highlights-week-14'; SLUG['2026_14_LAC_LV']='https://www.nfl.com/videos/chargers-vs-raiders-highlights-week-14'; SLUG['2026_14_MIN_NE']='https://www.nfl.com/videos/vikings-vs-patriots-highlights-week-14'
HUMAN=json.load(open('/tmp/w14p3/human_spotcheck.json')) if os.path.exists('/tmp/w14p3/human_spotcheck.json') else {}
man=[];obs=[];qa={'alignment_checked':0,'alignment_agree':0,'mismatch':0,'shell_downgraded':0}
for g in G:
    gid='2026_14_'+g; v=f'/tmp/w14p3/vid/{gid}.mp4'
    pr=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height:format=duration','-of','json',v],capture_output=True,text=True)
    j=json.loads(pr.stdout); h=hashlib.sha256(open(v,'rb').read()).hexdigest()
    vtt=f'/tmp/w14p3/vid/{gid}.vtt'; vb=os.path.getsize(vtt) if os.path.exists(vtt) else 0
    B=json.load(open(f'/tmp/w14p3/bug/{g}.json')); P=json.load(open(f'/tmp/w14p3/bug/{g}_plays.json'))
    man.append(dict(game_id=gid,footage_status='sampled_frames_from_official_highlight_reel',continuous_full_game='no',source_page=SLUG.get(gid,''),publisher='NFL.com official game highlights (public, no login)',duration_s=round(float(j['format']['duration']),1),resolution=f"{j['streams'][0]['width']}x{j['streams'][0]['height']}",sha256_local_copy=h,local_copy_retained='no (scratch in /tmp, deleted after extraction)',captions=('fragmentary (%d bytes)'%vb) if vb>10 else 'none',scorebug_rows_read=len(B['rows']),scorebug_rows_with_clock=sum(1 for r in B['rows'] if r.get('clock')),plays_matched_to_pbp=len(P),key_plays_model_read=sum(1 for o in P if o.get('vision'))))
    for o in P:
        vi=o.get('vision') or {}
        row=dict(game_id=gid,play_id=o['play_id'],qtr=o['qtr'],clock=o['clock'],posteam=o['posteam'],defteam=o['defteam'],down=o['down'],ydstogo=o['ydstogo'],play_type=o['play_type'],yards=o['yards'],pbp_desc=o['desc'],
          footage_source='NFL.com official highlight reel '+SLUG.get(gid,''),video_timestamp=f"{o['clip_t0']}-{o['clip_t1']}s (snap est {o['snap_t_est']}s)",
          match_method='scorebug read (qtr+clock+down/dist) -> nflverse pbp play_id')
        if not vi:
            row.update(verification_status='play_identity_matched_scorebug',visible_evidence='',inferred_mechanism='',coverage_assignment='not_determinable_from_highlight_reel',limitations='identity only; no tactical read run (non-key play)')
        elif vi.get('error'):
            row.update(verification_status='model_read_failed',visible_evidence='',inferred_mechanism='',coverage_assignment='not_determinable_from_highlight_reel',limitations=vi['error'][:80])
        elif vi.get('frames_show_this_play')!='yes':
            qa['mismatch']+=1
            row.update(verification_status='excluded_frames_do_not_show_play',visible_evidence=vi.get('visible_mechanism',''),inferred_mechanism='',coverage_assignment='not_determinable_from_highlight_reel',limitations='sampled frames missed or mis-timed the snap; excluded')
        else:
            off=vi.get('offense',{}); de=vi.get('defense',{}); ru=vi.get('rush',{}); t=vi.get('target_or_run',{})
            shell=de.get('shell')
            if shell not in('unclear',None) and not de.get('deep_area_fully_in_frame'): shell='unclear(deep area out of frame)'; qa['shell_downgraded']+=1
            import pandas as pd
            al=off.get('alignment'); agree=None
            sg=o.get('shotgun_pbp')
            ev=f"align={al}; recv L/R={off.get('receivers_left')}/{off.get('receivers_right')}; backs={off.get('backs_in_backfield')}; box={de.get('box_defenders')}; deep_safeties_visible={de.get('deep_safeties_visible')}; shell={shell}; press_CB={de.get('press_corners_visible')}; rushers={ru.get('rushers')}; blitz={ru.get('extra_rusher_or_blitz')}; pressure={ru.get('pressure_on_qb_by_bottom_frames')}; ball_area={t.get('ball_area')}; separation={t.get('receiver_separation')}; run_lane={t.get('run_lane')}"
            row.update(verification_status='play_identity_matched_scorebug; tactical_fields_model_read_unverified',visible_evidence=ev,inferred_mechanism=vi.get('visible_mechanism',''),coverage_assignment='not_determinable_from_highlight_reel',limitations='3 sampled broadcast frames (-1s,+1.5s,+3s); vision-model read, self-reported confidence %s not calibrated; %s'%(vi.get('confidence'),vi.get('limitations','')),model_alignment=al)
        hk=f"{gid}:{o['play_id']}"
        if hk in HUMAN:
            row['human_spotcheck']=HUMAN[hk]
        obs.append(row)
# alignment agreement vs pbp shotgun
import pandas as pd
p=pd.read_parquet('/tmp/nfl_grading_cache/play_by_play_2026.parquet',columns=['game_id','play_id','shotgun','qb_dropback'])
p=p.set_index(['game_id','play_id'])
for r in obs:
    al=r.get('model_alignment')
    if al in('shotgun','pistol','under_center'):
        sg=p.loc[(r['game_id'],float(r['play_id']))].shotgun if (r['game_id'],float(r['play_id'])) in p.index else None
        if sg is None: continue
        model_sg = al=='shotgun'
        r['pbp_shotgun']=int(sg); r['alignment_agrees_pbp']=int(model_sg==bool(sg))
        qa['alignment_checked']+=1; qa['alignment_agree']+=int(model_sg==bool(sg))
cols=['game_id','play_id','qtr','clock','posteam','defteam','down','ydstogo','play_type','yards','pbp_desc','footage_source','video_timestamp','match_method','verification_status','visible_evidence','inferred_mechanism','coverage_assignment','model_alignment','pbp_shotgun','alignment_agrees_pbp','human_spotcheck','limitations']
with open(f'{R}/film_observations_wk14.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore'); w.writeheader(); [w.writerow(r) for r in obs]
with open(f'{R}/footage_manifest_wk14.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(man[0].keys())); w.writeheader(); [w.writerow(r) for r in man]
import collections
qa['rows']=len(obs); qa['by_status']=dict(collections.Counter(r['verification_status'] for r in obs)); qa['human_spotchecked']=sum(1 for r in obs if r.get('human_spotcheck'))
qa['research_only']=True; qa['validated']=False; qa['projection_ready']=False; qa['production_weight']=0.0
json.dump(qa,open(f'{R}/film_qa_wk14.json','w'),indent=1)
print(json.dumps(qa))
