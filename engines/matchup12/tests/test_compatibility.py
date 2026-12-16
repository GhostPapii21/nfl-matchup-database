import json
import gzip
from pathlib import Path

from engines.matchup12.compatibility import packet


def test_week15_packet_reproduces_and_qb_override_is_specific():
    archive = Path(__file__).resolve().parents[3] / "research/matchup12_compatibility/week15.json.gz"
    historical = json.loads(gzip.decompress(archive.read_bytes()))
    computed = packet(2026, 15)
    assert historical == computed
    assert len(computed["games"]) == 16
    assert len(computed["defenses"]) == 32
    for windows in computed["defenses"].values():
        assert len(windows["last3"]["game_ids"]) == 3
        assert all(int(g.split("_")[1]) < 15 for g in windows["season"]["game_ids"])
    sf = computed["games"]["2026_15_SF_LAC"]["SF"]
    assert sf["observed_intersections"]
    unknown = packet(2026, 15, {"SF": "unobserved"})["games"]["2026_15_SF_LAC"]["SF"]
    assert unknown["observed_intersections"] == []
