"""Learning-memory audit (GHOST6 V6 sec. 7): every intake/lesson source -> collected / verified / graded /
integrated / recall / numeric weight. Read-only. Usage: python research/ghost6_v6_2026-12-21/learning_audit.py"""
import collections, glob, json, os, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from ghost6 import intake  # noqa: E402

def load(p):
    try:
        return json.load(open(p))
    except Exception as ex:  # noqa: BLE001
        return {"_error": str(ex)}

out = {"intake_files": [], "journal": {}, "native_ledger": {}, "gaps": []}
recon = set(intake.RECONCILED_INTAKES)
other_paths = sorted(set(glob.glob(f"{ROOT}/research/learning_memory/research_intake/*.json"))
                     | set(glob.glob(f"{ROOT}/research/learning_memory/*.json")))
for p in other_paths:
    rel = os.path.relpath(p, ROOT)
    d = load(p)
    notes = d.get("notes") or d.get("lessons") or d.get("records") or d.get("candidates") or []
    n = len(notes) if isinstance(notes, list) else 0
    st = collections.Counter(str((x or {}).get("status") or (x or {}).get("activation_status") or "?")
                             for x in notes if isinstance(x, dict))
    w = [x.get("numerical_weight", x.get("numeric_weight", x.get("weight"))) for x in notes if isinstance(x, dict)]
    out["intake_files"].append(dict(path=rel, schema=d.get("schema_version") or d.get("schema"), notes=n,
                                    note_status=dict(st), forecast_status=d.get("forecast_status"),
                                    file_numerical_weight=d.get("numerical_weight"),
                                    nonzero_note_weights=sum(1 for x in w if isinstance(x, (int, float)) and x),
                                    ingested_for_recall=rel in recon,
                                    reconciled_schema=d.get("schema_version") == "research_intake_reconciled_v1"))
    if d.get("schema_version") == "research_intake_reconciled_v1" and rel not in recon:
        out["gaps"].append(f"{rel}: reconciled intake NOT listed in ghost6.intake.RECONCILED_INTAKES (silent recall gap)")
for path in recon:
    if not os.path.exists(os.path.join(ROOT, path)):
        out["gaps"].append(f"{path}: listed for recall but missing")
# journal
for jf in glob.glob(f"{ROOT}/research/ghost6_state/journal/*/*.jsonl"):
    writer = jf.split("/")[-2]
    c = collections.Counter()
    for line in open(jf):
        try:
            r = json.loads(line)
        except Exception:  # noqa: BLE001
            c["_unparseable"] += 1
            continue
        b = r.get("body") or {}
        c[(r.get("kind") or "?", str(b.get("activation_status") or b.get("status") or ""))] += 1
    out["journal"].setdefault(writer, collections.Counter()).update(c)
out["journal"] = {w: {f"{k[0]}|{k[1]}" if isinstance(k, tuple) else k: v for k, v in c.items()}
                  for w, c in out["journal"].items()}
# native ledger
L = load(f"{ROOT}/research/learning_memory/ledger.json")
lessons = L.get("lessons") or L.get("records") or []
if isinstance(lessons, dict):
    lessons = list(lessons.values())
out["native_ledger"] = dict(lessons=len(lessons),
                            status=dict(collections.Counter(str(x.get("status")) for x in lessons if isinstance(x, dict))),
                            nonzero_weight=sum(1 for x in lessons if isinstance(x, dict) and (x.get("weight") or 0) != 0),
                            updated=L.get("updated_at") or L.get("as_of"))
# ghost6 health (readback)
try:
    h = subprocess.run([sys.executable, "-m", "ghost6", "health"], cwd=ROOT, capture_output=True, text=True, timeout=300)
    out["ghost6_health_exit"] = h.returncode
    out["ghost6_health_tail"] = (h.stdout or h.stderr)[-1500:]
except Exception as ex:  # noqa: BLE001
    out["ghost6_health_exit"] = str(ex)
json.dump(out, sys.stdout, indent=1, default=str)
