"""Test-only readers for immutable original dashboard-board bytes."""
import builtins
import gzip
import hashlib
import io
import json
from pathlib import Path

import pytest

BOARDS = Path(__file__).parent / "fixtures" / "week13_qb_boards"
BLOBS = {
    "2026_12_NO_CIN": "b703ed5a1f2dff005eda4768117d69ca3f136f08",
    "2026_13_BUF_NE": "73e642fd04f47e7008f4864e2bc7f58d86b72879",
    "2026_13_PHI_ARI": "fad52b38285fb372e353debfafdeaabe84834c29",
    "2026_13_SF_NYG": "71bd968a7fd7b5132962780ba403e4d69c0f1fdc",
}


@pytest.fixture
def historical_dashboard_board(monkeypatch):
    """Intercept the exact board read only; all roster/guard behavior stays native."""
    from engines.sim_v7 import cli

    def serve(game_id):
        raw = gzip.decompress((BOARDS / f"{game_id}.json.gz").read_bytes())
        assert hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == BLOBS[game_id]
        name = Path(cli.D.REPO) / "dashboard" / "data" / f"{game_id}.json"
        original = builtins.open

        def read(file, mode="r", *args, **kwargs):
            if isinstance(file, (str, Path)) and Path(file) == name and mode == "r":
                return io.StringIO(raw.decode("utf-8"))
            return original(file, mode, *args, **kwargs)

        monkeypatch.setattr(cli, "open", read, raising=False)
        return json.loads(raw)
    return serve
