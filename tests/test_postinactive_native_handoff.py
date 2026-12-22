"""Synthetic evidence; deliberately does not invoke any real models or use today's games."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

from personnel.tests.test_official_inactives_bridge import ASOF, G, KO, case
from tools import run_week15_native_plan as P, week15_native_sim as W


@pytest.mark.parametrize('mode,expected_stages', [
    (None, ['sim_v7', 'spatial', 'dooe']),
    ('tampered', []),
    ('wrong_frozen', ['sim_v7']),
])
def test_plan_native_postinactive_handoff(tmp_path, monkeypatch, mode, expected_stages):
    root = tmp_path / 'source'
    board = root / 'dashboard' / 'data' / f'{G}.json'
    board.parent.mkdir(parents=True)
    board.write_text('{}')
    fixture = case(tmp_path, mode)
    evidence = {k: str(fixture[k]) for k in W.POST_FIELDS}
    wrapped = dict(schema='ghost6-week15-native-plan/1', stage='postinactive_research',
                   games=[dict(game=G, kickoff_utc=KO, forecast_at=ASOF, cutoff='2026-12-19', n=300,
                               timeout_seconds=60, board_sha256=hashlib.sha256(board.read_bytes()).hexdigest(),
                               postinactive=evidence)])
    plan = tmp_path / 'plan.json'
    plan.write_text(json.dumps(wrapped))
    plan_pin = hashlib.sha256(plan.read_bytes()).hexdigest()
    clock = P.timestamp(ASOF)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=timezone.utc):
            return clock

    monkeypatch.setattr(P, 'now', lambda: clock)
    monkeypatch.setattr(W, 'datetime', Clock)
    monkeypatch.setattr(W, 'ROOT', root)
    import sunday.kickoff
    monkeypatch.setattr(sunday.kickoff, 'nfl_official_kickoff', lambda *x: dict(
        status='OK', kickoff_utc=P.timestamp(KO), pregame_capture=True, as_of=ASOF,
        retrieved_utc=ASOF, source='mock-owned-official'))
    from engines.sim_v7 import lesson_gate
    monkeypatch.setattr(lesson_gate, 'validate_operational_board', lambda *a, **kw: None)
    monkeypatch.setitem(sys.modules, 'engines.sim_v7.cli', SimpleNamespace(acceptance_receipt=lambda d, n_required: {
        'status':'EXECUTED', 'primary_cells':[{'method':m,'scenario':s,'status':'OK','trial_count':n_required}
                                            for m in ('mc','gr','bias') for s in W.PRIMARY]}))
    recall = dict(subject_id=G, forecast_at=ASOF, kickoff=KO, recall_id='mock-recall')
    monkeypatch.setitem(sys.modules, 'engines.sim_v7.frozen_recall', SimpleNamespace(
        verify_frozen_recall=lambda game, artifact, **kw: (
            None, hashlib.sha256(artifact.read_bytes()).hexdigest(), recall)))
    monkeypatch.setattr(W.subprocess, 'check_output', lambda *a, **kw: 'a' * 40)
    monkeypatch.setattr(W, 'state_hashes', lambda _: {})
    monkeypatch.setattr(W, 'collect_ghost6', lambda *a: {'status':'VERIFIED'})
    monkeypatch.setattr(P, 'market_sidecar', lambda *a, kickoff_utc: ('NOT_TESTED' if kickoff_utc == KO else pytest.fail('wrong kickoff')))
    monkeypatch.setattr(P, 'archive_sidecar', lambda *a: {'status':'NOT_ENABLED'})
    dispatched = []

    def fake_stage(args, **kw):
        stage = {'engines.sim_v7.cli':'sim_v7','engines.spatial.slate':'spatial','engines.dooe.slate':'dooe'}[args[2]]
        dispatched.append(stage)
        dest = Path(args[args.index('--out')+1])
        meta = {'lesson_recall':recall,'projection_ready':False}
        if stage == 'sim_v7':
            scenario = Path(args[args.index('--personnel')+1])
            doc = json.loads(scenario.read_bytes())[G]
            meta['game'] = {'board_sha256':wrapped['games'][0]['board_sha256'],
                            'personnel_scenario':{'ledger_fingerprint':doc['ledger_snapshot']['fingerprint']},
                            'exclude': ['00-0000001'] if mode == 'wrong_frozen'
                            else ['00-0000001','00-0000002']}
        else:
            assert '--personnel' not in args
            frozen = Path(args[args.index('--frozen')+1]) / f'{G}.sim_v7.json'
            meta['frozen_input_sha256'] = hashlib.sha256(frozen.read_bytes()).hexdigest()
        artifact = dest / f'{G}.{W.SUFFIX[stage]}.json'
        artifact.write_text(json.dumps({'meta':meta,'records':[
            {'game_id':G,'source_cutoff':'2026-12-19','trial_count':300,'projection_ready':False}]}))
        if stage == 'dooe':
            (dest / f'{G}.dooe_receipt.json').write_text(json.dumps(
                {'output_sha256':hashlib.sha256(artifact.read_bytes()).hexdigest()}))

    monkeypatch.setattr(W.subprocess, 'run', fake_stage)
    if mode == 'tampered':
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            P.load_plan(plan, plan_pin, root)
        assert dispatched == []
        return
    slate = P.load_plan(plan, plan_pin, root)
    out = tmp_path / 'result'
    def invoke(argv, **kw):
        arg = json.loads(argv[argv.index('--postinactive-research')+1])
        actual = W.run(G, out, n=300, cutoff='2026-12-19',forecast_at=ASOF,seed=4,
                       timeout=60,postinactive_research=arg)
        assert not actual['accepted']
        return SimpleNamespace(returncode=0 if actual['status']=='EXECUTED_RESEARCH_ONLY' else 2)
    P.dispatch(slate, out, root, invoke=invoke, clock=lambda:clock)
    assert dispatched == expected_stages
    report = json.loads((out / G / 'native_receipt.json').read_text())
    assert bool(report['postinactive_research'].get('applied_verified')) == (mode is None)
    assert report['projection_ready'] is False
    if mode is None:
        assert report['stages']['sim_v7']['status'] == report['stages']['dooe']['status'] == 'EXECUTED'
    else:
        assert 'stable IDs' in report['stages']['sim_v7']['reason']
