#!/usr/bin/env bash
# Quarantine reproduction for learning-loop blockage (refs NFL-98). Scratch only.
Q=/workspace/tmp/lf_quarantine; WT=/workspace/wt-learning-fix-20261211
mkdir -p $Q/closed_loop && (cd /workspace/rcv-layer/closed_loop && tar --exclude=./film_mechanisms/frames_local --exclude=./film_mechanisms/walk_forward/cache -cf - . | tar -xf - -C $Q/closed_loop)
cp $WT/research/learning_memory/ledger.json $Q/ledger_main_copy.json
echo "== R1 box loop rerun (needs /tmp/pgr)"; ls -d /tmp/pgr 2>&1
(cd $Q/closed_loop && timeout 180 python3 weekly_loop.py --no-pull 2>&1 | tail -4; echo "rc=$?")
echo "== R2 repo sim/engines readers of box registries"
(cd $WT && grep -rIl "LESSON_REGISTRY\|CANDIDATES_REGISTRY\|film_lessons_wk1_12\|rcv-layer" engines tools sunday pipeline 2>/dev/null | wc -l)
echo "== R3 ledger statuses + recall dispositions for Wk14 games (main ledger copy)"
(cd $WT && python3 - <<'PY'
import json,collections
from engines.learning_memory import load,current_lessons,recall
from engines.sim_v7.lesson_draw import recall_defenses, draw_for
d=load('/workspace/tmp/lf_quarantine/ledger_main_copy.json')
L=current_lessons(d)
print('current lessons',len(L),collections.Counter(x['status'] for x in L))
print('max evidence_as_of',max(x['evidence_as_of'] for x in L))
games=['2026_14_DAL_DET','2026_14_LAC_BUF','2026_14_SEA_ATL']
disp=collections.Counter(); shifts={}
for g in games:
  doc,rec,feat=recall_defenses(g,'2026-12-13T15:00:00Z','2026-12-13T18:00:00Z','/workspace/tmp/lf_quarantine/ledger_main_copy.json')
  for t,rc in rec.items():
    for l in rc['lessons']: disp[(l['disposition'],l['reason'])]+=1
  shifts[g]={t:v['inside_rb_shift'] for t,v in draw_for(rec,feat).items()}
print('dispositions',dict(disp)); print('draw shifts',shifts)
PY
)
echo "== R4 render cron branch vs main"
(cd $WT && git rev-list --count origin/research/autonomous-learning-20261206..origin/main; grep -n "permissions" -A1 .github/workflows/autonomous-learning.yml; grep -n "git push\|git commit" tools/run_autonomous_research.sh | wc -l)
echo "== R5 film governance on main (rc) and film lesson statuses"
(cd $WT && timeout 120 python3 research/film_mechanisms/tools/governance_check.py >/dev/null 2>&1; echo rc=$?; python3 -c "
import json,collections;d=json.load(open('research/film_mechanisms/film_lessons_wk1_12.json'));print(collections.Counter(l.get('status') for l in d['lessons']))")
(cd /workspace/wt-film-wf-20261210 2>/dev/null && timeout 120 python3 research/film_mechanisms/tools/governance_check.py >/dev/null 2>&1; echo "film-mechanisms-wf branch governance rc=$?")
echo "== R6 box registry eligible lessons that never reach repo ledger"
python3 - <<'PY'
import json,collections
d=json.load(open('/workspace/rcv-layer/closed_loop/LESSON_REGISTRY_v3_1.json'))
c=collections.Counter(v['status'] for v in d['lessons'].values()); print(dict(c))
print([k for k,v in d['lessons'].items() if v['status']=='eligible-for-approval'])
PY
