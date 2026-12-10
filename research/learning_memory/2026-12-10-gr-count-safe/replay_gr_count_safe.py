import argparse, json, subprocess, resource, hashlib, time
from pathlib import Path
import numpy as np
from engines.sim_v7 import cli, engine as E, data as D, lesson_gate as LG

parser=argparse.ArgumentParser(description="Research-only protected GR replay on pinned MIN–NE inputs.")
parser.add_argument("--out", type=Path, required=True)
root=parser.parse_args().out
root.mkdir(parents=True, exist_ok=True)
if any((root / name).exists() for name in ("receipt.json", "research-distributions.json")):
    parser.error("use a new research output directory")
gid='2026_14_MIN_NE'
now='2026-12-10T12:39:46+00:00'
boardpath=Path('dashboard/data')/(gid+'.json')
board=json.loads(boardpath.read_text())
receipt, forecast, kickoff=LG.receipt_for_board(gid,board,now)
original=E.run_cells
raw={}

def save(*args,**kwargs):
    run=original(*args,**kwargs)
    game=args[0]
    G=run['results']['gr']
    F,U=run['fav'],run['dog']
    for scenario,cell in G['cells'].items():
        X=cell['X']
        assert cell['execution_status']=='OK',cell['execution_status']
        assert cell['trial_count']==100000
        assert cli._exact_team_score_status(X,game)=='OK'
        keys = [k for k in X if k.partition('|')[2] in {'att','cmp','passtd','car','rushtd','tgt','rec','rectd'}]
        assert keys and all(np.all(np.isfinite(X[k]) & (X[k] >= 0) & (X[k] == np.floor(X[k]))) for k in keys)
        for k in keys:
            player, stat = k.split('|')
            parent = {'rec':'tgt','cmp':'att'}.get(stat)
            if parent:
                assert np.all(X[k] <= X[player+'|'+parent])
        H=X[F+'|q1']+X[F+'|q2']-X[U+'|q1']-X[U+'|q2']
        m=X[F+'|pts']-X[U+'|pts']
        assert E.classify(H,m,include_residual=False)[scenario].all()
        tot=X[F+'|pts']+X[U+'|pts']
        h=hashlib.sha256()
        for k,v in sorted(X.items()):
            h.update(k.encode()+b'\x00'+str(v.dtype).encode()+b'\x00'+v.tobytes())
        raw[scenario]=dict(accepted=cell['trial_count'],raw_trials=G['raw_trials'],
           method_seed=G['seed'],integer_team_scores=True,quarter_scores_reconcile=True,
           class_membership_all_trials=True, integer_count_columns_verified=len(keys),distribution_sha256=h.hexdigest(),
           per_scenario_rate=cell['acceptance_rate'],draw_integrity=cell['integrity'],
           diagnostic_total45_pushes=int((tot==45).sum()),
           diagnostic_fav_margin3_pushes=int((m==3).sum()))
    return run

E.run_cells=save
t=time.monotonic()
doc=cli.simulate_game(gid, n=100_000, methods=('gr',), include_residual=False,
                      batch=20_000, seed=20261129, log=lambda x: print(x,flush=True),
                      as_of=now, lesson_recall=receipt, require_lesson_recall=True,
                      forecast_at=forecast, kickoff=kickoff, gr_exact_scores=True)
report={'scope':'RESEARCH_ONLY_BOARD_PINNED_INPUT_DIAGNOSTIC_NOT_A_FORECAST_LOCK',
        'game_id':gid,'forecast_clock':forecast,'kickoff':kickoff,
        'source_note':'Unmodified repo board; candidate consumed pinned default SIM V7 PBP and roster, not exact board-declared upstream bytes. No game-day inactives, no production calibration.',
        'code_sha':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        'input_hash':doc['records'][0]['input_hash'],'board_sha256':D.sha256_file(boardpath),
        'pinning':{'pbp_and_identity':doc['meta']['provenance'],
                   'actual_roster':{'path':cli.ROSTER_2026,'sha256':D.sha256_file(cli.ROSTER_2026)},
                   'board_declared_roster':board['sources']['rosters']['sha256'],
                   'board_declared_pbp':board['sources']['pbp']['sha256']},
        'recall_receipt':receipt,'scoring_replay':doc['meta']['gr_scoring_replay'],
        'calibration_gate':doc['meta']['probability_calibration_gate'],
        'runtime_seconds':round(time.monotonic()-t,2),'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'cells':raw,'projection_ready':False}
(root/'receipt.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
(root/'research-distributions.json').write_text(json.dumps(doc,default=float)+'\n')
print(json.dumps({k:v for k,v in report.items() if k in ('cells','runtime_seconds','peak_rss_kib','code_sha')},indent=2),flush=True)
