"""Read back existing native NPZ archives, fail closed on conservation or binding."""
from pathlib import Path
import hashlib
import json
import zipfile
import numpy as np

root = Path(__file__).parent
for path in sorted(root.glob("sample_native*/*/*.npz")):
    src = path.read_bytes()
    with np.load(path, allow_pickle=False) as archive, zipfile.ZipFile(path) as z:
        doc = json.loads(z.read("manifest.json"))
        assert doc["input_hash"] == hashlib.sha256((path.parent/"config.json").read_bytes()).hexdigest()
        assert len(doc["cells"]) == 8
        assert not doc["projection_ready"]
        for cell in doc["cells"]:
            field = lambda k: archive[cell["prefix"] + k]
            assert cell["status"] == "EXPORTED" and cell["trial_count"] == 1500
            assert np.array_equal(field("receiver_target_budget"),field("team_target_budget"))
            assert np.array_equal(field("receiver_target_budget"),field("receiver_targets").sum(axis=1) + field("other_receiver_targets"))
            categories = sum(field(k) for k in ("throwaways","spikes","batted_passes","other_non_targets"))
            assert np.array_equal(field("pass_attempts"),field("receiver_target_budget")+categories)
            assert not np.any(field("unclassified_attempts"))
    assert hashlib.sha256(src).hexdigest() == json.loads((path.parent/"receipt.json").read_bytes())["sha256"]
    print(path, hashlib.sha256(src).hexdigest(), "8 cells PASS")
