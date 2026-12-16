
import json,csv,os,re
R='/tmp/w14p1/repo/research/week14_p4_lessons'; os.makedirs(R,exist_ok=True)
L=json.load(open('/tmp/w14p3/p4_answers.json'))
D=json.load(open('/tmp/w14p3/digest.json'),parse_constant=lambda c:None)
Q=['What Ghost6 correctly predicted','Why the prediction succeeded','What Ghost6 incorrectly predicted','Why the prediction failed','Offensive strengths underestimated','Defensive weaknesses overlooked','Pregame indicators that could have identified the outcome','Is the mechanism repeatable','Contradictory historical evidence','What to investigate in future comparable matchups']
TAG=['graded_fact','hypothesis','graded_fact','pbp_verified_fact+hypothesis','pbp_verified_fact','pbp_verified_fact+hypothesis','hypothesis','hypothesis','pbp_verified_fact','research_question']
W=0;Lo=0
rows=[]
md=['# Week 14 - Phase 4: learning from every game (RESEARCH ONLY)','','Not validated. Not betting advice. projection_ready=false. Production weight of every finding below = 0.0. No game is marked learning-complete. Nothing here was written to Ghost6 permanent memory or the shared ledger.','',
'Sources: Phase 2 native grades (PR #321, grading/results/2026_14_*.jsonl, research/week14_p2_native_grading/), blueprint grades, nflverse play-by-play (sha256 4db75237...), Wk1-13 team rates computed from the same pbp, Phase 3 film observations (research/week14_p3_film/).','',
'Evidence tags: graded_fact = from Phase 2 grading; pbp_verified_fact = computed from nflverse pbp; hypothesis = an interpretation, not validated; research_question = what to test next.','']
for g,ans in L.items():
    d=D['2026_14_'+g]; f={k:v for k,v in d['final'].items() if k not in('pulled_utc','source')}
    pw=sum(v[0] for v in d['props_by_mkt'].values()); pl=sum(v[1] for v in d['props_by_mkt'].values()); W+=pw; Lo+=pl
    md+=[f'## 2026_14_{g} - final {f} - flagged props {pw}-{pl} (graded, research only)','']
    for i,(q,a) in enumerate(zip(Q,ans)):
        md.append(f'{i+1}. **{q}** [{TAG[i]}]: {a}')
        rows.append(dict(game_id='2026_14_'+g,question_no=i+1,question=q,answer=a,evidence_tag=TAG[i],production_weight=0.0,validated=False))
    md.append('')
md.insert(8,f'Week 14 flagged-prop record across 15 games (Phase 2 grades): {W}-{Lo}. Team-total misses of 15+ points: BUF_GB, NO_CAR, LAC_LV, TB_BAL, MIN_NE, IND_PHI (over/under errors in both directions).\n')
open(f'{R}/lessons_wk14.md','w').write('\n'.join(md)+'\n')
with open(f'{R}/ten_questions_wk14.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(rows[0].keys())); w.writeheader(); [w.writerow(r) for r in rows]
C=[
('V1','verified_observation','In the film-matched clips, the vision-model read agreed with pbp shotgun/under-center on 158/198 plays (79.8%). It called 40 of 57 under-center snaps shotgun, so model tactical reads are not reliable without human review.','all 15 (film_qa_wk14.json)'),
('V2','verified_observation','No Week 14 footage available without login was continuous all-22 or full-game. All 15 sources are official NFL.com highlight reels (197-389 s), so coverage assignments could not be determined from any of them.','footage_manifest_wk14.csv'),
('V3','verified_observation','QB-change games produced the largest passing-yard misses in both directions: McCord +136 vs proj, Richardson +115, Rudolph +67, McKee -158.','CHI_MIA, IND_PHI, PIT_JAX'),
('V4','verified_observation','Sacks taken were far above the offense\'s Wk1-13 rate in LV (7 vs 2.33/g), NYG (6 vs 2.83/g) and TB (6 vs 3.08/g).','LAC_LV, NYG_SEA, TB_BAL'),
('V5','verified_observation','Seven lead RBs across 5 games were overprojected when their offense passed its way to points or trailed: Stevenson, Etienne, Estime, Irving, Henry, Hampton, J.Coleman.','MIN_NE, NO_CAR, TB_BAL, LAC_LV, DEN_NYJ'),
('V6','verified_observation','Deep-role WRs vs defenses allowing many explosive passes beat their projections by large margins: J.Williams +66 vs TEN (4.25 explosive passes allowed/g), Q.Johnston +107 vs LV, JSN +66 vs NYG.','TEN_DET, LAC_LV, NYG_SEA'),
('V7','verified_observation','6 of 15 game totals missed by 15+ points (77, 87, 59, 65, 19, 27 actual).','BUF_GB, NO_CAR, LAC_LV, TB_BAL, MIN_NE, IND_PHI'),
('H1','hypothesis','Run a QB-identity/status gate at packet time and re-project when it changes. On a change, widen QB/WR intervals rather than shifting the mean.','V3'),
('H2','hypothesis','Model the opponent defense\'s explosive passes allowed x WR deep-target share as an interaction feature for WR yard ceilings.','V6'),
('H3','hypothesis','Model sacks as an OL pass-pro vs DL pass-rush matchup, not a team constant.','V4'),
('H4','hypothesis','Make RB yards conditional on the opponent\'s run-D vs pass-D EPA split and on win probability/script.','V5'),
('H5','hypothesis','Game-total distributions are too narrow; check the calibration of total tails in the sims.','V7'),
('H6','hypothesis','A short week (TNF) suppresses scoring (MIN_NE 19 total). Single game; needs a multi-season test.','MIN_NE'),
('H7','hypothesis','A backup QB concentrates targets in deep shots to the WR1 (Metcalf 91 on Rudolph), raising WR1 yards while team points fall.','PIT_JAX'),
]
with open(f'{R}/candidate_lessons_wk14.csv','w',newline='') as fh:
    w=csv.writer(fh); w.writerow(['id','type','statement','evidence','production_weight','validated','ghost6_review_required','write_to_permanent_memory'])
    for c in C: w.writerow(list(c)+[0.0,False,True,False])
json.dump({'research_only':True,'validated':False,'projection_ready':False,'production_weight':0.0,'games':len(L),'answers':len(rows),'validated_predictive_mechanisms':0,'verified_observations':sum(1 for c in C if c[1]=='verified_observation'),'hypotheses':sum(1 for c in C if c[1]=='hypothesis'),'props_record_wk14':[W,Lo],'learning_complete_games':0},open(f'{R}/summary.json','w'),indent=1)
print(W,Lo,len(rows))
