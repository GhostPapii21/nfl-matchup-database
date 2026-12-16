import csv, json, hashlib, pathlib
D = pathlib.Path(__file__).resolve().parents[1] / "research" / "week14_p5_breakout_integration"

def test_board_keeps_all_60():
    rows = list(csv.DictReader(open(D / "board_all60_with_lesson_flags.csv")))
    assert len(rows) == 60
    assert sum(r["result"] == "HIT" for r in rows) == 31
    for w in range(9, 15):
        assert sum(int(r["week"]) == w for r in rows) == 10

def test_freeze_hash_matches():
    s = json.load(open(D / "shadow_challengers_wk15_18.json"))
    h = s.pop("freeze_hash_sha256"); s.pop("freeze_hash_method")
    assert hashlib.sha256(json.dumps(s, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == h

def test_research_only_flags():
    s = json.load(open(D / "shadow_challengers_wk15_18.json"))
    assert s["research_only"] is True and s["validated"] is False
    assert s["projection_ready"] is False and s["production_weight"] == 0.0
    assert s["scoring_protocol"]["weeks"] == [15, 16, 17, 18]

def test_eval_labelled_in_sample():
    rows = list(csv.DictReader(open(D / "topk_eval_descriptive.csv")))
    assert rows[0]["config"] == "candidate_31_dedup" and rows[0]["hits_2026_wk9_14_INSAMPLE"] == "31"
    assert all("in-sample" in r["label"] for r in rows)

def test_script_hash_recorded():
    s = json.load(open(D / "shadow_challengers_wk15_18.json"))
    rec = s["code_and_inputs_sha256"]["research/week14_p5_breakout_integration/scripts/phase5_eval.py"]
    assert hashlib.sha256((D / "scripts" / "phase5_eval.py").read_bytes()).hexdigest() == rec
