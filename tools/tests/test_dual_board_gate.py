"""Dual-board gate: actual bytes, exact source, clocks and partial status."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import dual_board_gate as G

AT="2026-12-22T20:00:00+00:00"
KICK="2026-12-25T01:15:00+00:00"
GID="2026_16_HOU_PHI"
def fixture():
    board={"game":{"game_id":GID,"season":2026,"week":16,"away":"HOU","home":"PHI"},
           "result":None,"board_built_utc":AT,"generated_utc":AT,"sources":{}}
    raw=G.canonical(board)
    payload={"schema":"ghost6-dual-board-data/1",**board["game"],
             "kickoff_utc":KICK,"evidence_cutoff_utc":AT,
             "source":{"sha256":G.digest(raw),"clock":AT},
             "teams":{"HOU":{"players":{"00-0000001":{}}},"PHI":{"players":{"00-0000002":{}}}},
             "qb_decisions":{"HOU":{"status":"confirmed","player_id":"00-0000001"},
                             "PHI":{"status":"confirmed","player_id":"00-0000002"}},
             "missing_data":[{"required":False,"field":"tracking","reason":"not available"}]}
    return board,raw,payload
def render(payload,kind):
    component=next(v[1] for v in G.COMPONENTS.values() if v[0]==kind)
    return "<html>"+component+payload["game_id"]+G.digest(G.canonical(payload))+"</html>"

class GateTest(unittest.TestCase):
    def test_valid_optional_missing(self):
        b,r,p=fixture()
        self.assertEqual(G.validate_payload(p,b,r,AT),[])
    def test_required_missing_and_qb_conflict(self):
        b,r,p=fixture()
        p["qb_decisions"]["PHI"]["status"]="conflict"
        p["missing_data"][0]["required"]=True
        issues=G.validate_payload(p,b,r,AT)
        self.assertIn("UNRESOLVED_QB:PHI",issues)
        self.assertTrue(any(x.startswith("REQUIRED_DATA_MISSING") for x in issues))
    def test_wrong_game_hash_and_future(self):
        for key,value in [("game_id","wrong"),("week",15),("home","KC"),("source",{"sha256":"bad","clock":AT}),
                          ("evidence_cutoff_utc",KICK),("kickoff_utc",AT)]:
            b,r,p=fixture();p[key]=value
            with self.assertRaises(ValueError,msg=key):
                G.validate_payload(p,b,r,AT)
    def test_corrupt_artifact_wrong_version_missing(self):
        b,r,p=fixture()
        with tempfile.TemporaryDirectory() as d:
            q=Path(d);receipt={"schema":G.SCHEMA,"game_id":GID,"board_sha256":G.digest(r),"artifacts":{}}
            files={"payload":("payload.json",G.canonical(p),None)}
            for key,(kind,component,filename) in G.COMPONENTS.items():
                files[key]=(filename,render(p,kind).encode(),component)
            for key,(filename,raw,component) in files.items():
                (q/filename).write_bytes(raw)
                receipt["artifacts"][key]={"path":filename,"sha256":G.digest(raw)}
                if component:receipt["artifacts"][key]["renderer_id"]=component
            self.assertTrue(G.validate_artifacts(q,p,render,receipt,r))
            for key in G.COMPONENTS:
                e=receipt["artifacts"][key];version=e["renderer_id"];e["renderer_id"]="wrong"
                with self.assertRaises(ValueError):G.validate_artifacts(q,p,render,receipt,r)
                e["renderer_id"]=version
                f=q/e["path"];old=f.read_bytes();f.unlink()
                with self.assertRaises(OSError):G.validate_artifacts(q,p,render,receipt,r)
                f.write_bytes(old+b"!")
                # Even a self-consistent altered hash cannot pass.
                e["sha256"]=G.digest(f.read_bytes())
                with self.assertRaises(ValueError):G.validate_artifacts(q,p,render,receipt,r)
                f.write_bytes(old);e["sha256"]=G.digest(old)
    def test_immutable_and_partial(self):
        b,r,p=fixture();p["qb_decisions"]["PHI"]["status"]="conflict"
        with tempfile.TemporaryDirectory() as d:
            q=Path(d);src=q/"board.json";src.write_bytes(r)
            g=G.prepare({"game_id":GID,"path":src},q/"out",as_of=AT,
                        builder=lambda *a,**kw:p,renderer=render)
            self.assertTrue(g["renderer_ready"])
            self.assertFalse(g["data_complete"] or g["research_complete"] or g["simulation_ready"] or g["production_certified"])
            with self.assertRaises(ValueError):G._write_immutable(q/"out"/GID/"payload.json",b"different")
            self.assertFalse(G.native_acceptance({}, {"doc":{}}, g)["accepted"])

if __name__=="__main__":unittest.main()

