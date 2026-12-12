import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("evaluate.py")
SPEC = importlib.util.spec_from_file_location("paired_eval", SCRIPT)
E = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(E)
H = "0"*64


class TestPairs(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.doc={"schema":E.SCHEMA,"authenticated_experiment_freeze_utc":"2026-11-01T00:00:00Z",
                  "selection_or_training_game_ids":["TRAIN"],"pairs":[]}
    def write(self,name,obj):
        p=self.base/name
        b=json.dumps(obj,sort_keys=True).encode()
        p.write_bytes(b)
        return {"path":name,"sha256":hashlib.sha256(b).hexdigest()}
    def add_pair(self,g="GAME", **kwargs):
        pair={"game_id":g,"market_id":"x","actual_kickoff_utc":"2026-12-01T18:01:00Z",
              "official_final_utc":"2026-12-01T21:30:00Z","official_outcome":"push"}
        pair["official_outcome_receipt"]=self.write(g+"-outcome",pair)
        a={"game_id":g,"market_id":"x","scope":"unconditional","execution_status":"OK",
           "issued_at_utc":"2026-12-01T10:00:00Z","latest_source_available_utc":"2026-11-30T23:00:00Z",
           "code_sha256":H,"base_configuration_sha256":H,"source_inputs_sha256":H,
           "personnel_sha256":H,"native_model":"mc","seed":42,"trial_count":100000,
           "exact_probabilities":{"under":.3,"push":.2,"over":.5}}
        b=dict(a,arm="baseline",applied_lessons=[])
        lesson={"lesson_id":H,"chronology_basis":"verified_actual_clocks",
                "latest_selection_outcome_utc":"2026-10-30T05:00:00Z",
                "selection_source_available_utc":"2026-10-30T13:00:00Z",
                "authenticated_first_activation_utc":"2026-10-31T21:00:00Z",
                "selection_game_ids":["TRAIN"]}
        lesson["activation_receipt"]=self.write(g+"-active",lesson)
        l=dict(a,arm="learning",exact_probabilities={"under":.2,"push":.6,"over":.2},applied_lessons=[lesson])
        l.update(kwargs)
        for k,x in (("baseline",b),("learning",l)):
            pair[k]={**self.write(g+"-"+k,x),"authenticated_first_publication_utc":"2026-12-01T10:05:00Z"}
        self.doc["pairs"].append(pair)
        return pair
    def go(self):
        return E.evaluate(self.doc,self.base)
    def test_paired_push_and_no_effect_not_dropped(self):
        self.add_pair()
        self.add_pair("EQUAL", exact_probabilities={"under":.3,"push":.2,"over":.5})
        out=self.go()
        self.assertEqual(out["admission"],{"eligible":1,"eligible_no_probability_effect":1})
        self.assertAlmostEqual(out["metrics"]["three_way_brier"]["improvement"],.37)
        self.assertEqual(out,self.go())
    def test_rejects_source_changes_late_arms_duplicate_training(self):
        pair=self.add_pair("LATE")
        pair["learning"]["authenticated_first_publication_utc"]=pair["actual_kickoff_utc"]
        self.add_pair("SEED",seed=41)
        self.add_pair("TRAIN")
        self.add_pair("TWICE")
        self.doc["pairs"].append(copy.deepcopy(self.doc["pairs"][-1]))
        self.assertEqual(self.go()["admission"],{"different_replay_inputs":1,"duplicate_market_pair":2,
             "selection_or_training_game":1,"unverified_pregame_publication":1})
    def test_refuses_outcome_or_blob_tampering(self):
        p=self.add_pair("FLIP")
        p["official_outcome"]="over"
        p=self.add_pair("TAMPER")
        (self.base/p["learning"]["path"]).write_text("{}")
        self.assertEqual(self.go()["admission"],{"outcome_receipt_identity_or_class_mismatch":1,
                                               "unverified_member_bytes":1})
    def test_rejects_week_proxy_late_activation_and_unbound_receipt(self):
        for game,key,value in (("PROXY","chronology_basis","week_index_proxy_not_official_kickoff"),
                               ("LATE","authenticated_first_activation_utc","2026-11-02T00:00:00Z"),
                               ("MISMATCH","lesson_id","f"*64)):
            pair=self.add_pair(game)
            arm=json.loads((self.base/pair["learning"]["path"]).read_bytes())
            arm["applied_lessons"][0][key]=value
            pair["learning"].update(self.write(game+"-learning",arm))
        self.assertEqual(self.go()["admission"],{"late_or_unverified_lesson_activation":1,
             "lesson_activation_receipt_mismatch":1,"unverified_lesson_chronology":1})
    def test_actual_cli_refuses_manifest_mismatch(self):
        f=self.write("manifest",self.doc)
        out=subprocess.run([sys.executable,str(SCRIPT),"--manifest",str(self.base/f["path"]),
                            "--manifest-sha256",f["sha256"]],capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(out.stdout)["status"],"no_independently_admitted_applied_pairs")
        bad=subprocess.run([sys.executable,str(SCRIPT),"--manifest",str(self.base/f["path"]),
                            "--manifest-sha256",H],capture_output=True,text=True)
        self.assertEqual(bad.returncode,2)
