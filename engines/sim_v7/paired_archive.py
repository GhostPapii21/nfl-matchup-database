"""Write verified native component draws to an append-only Parquet artifact."""
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

import pyarrow as pa
import pyarrow.parquet as pq

from engines.autonomous_learning import digest, stamp
from postgame_review.combined_yards import canonical_game_id, canonical_player_id, paired_combined_draws


def clean_revision(repo):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("paired archival requires a clean tracked checkout")
    return git("rev-parse", "HEAD")


def write(path, *, game_id, forecast_at, kickoff, source_cutoff, input_hash, code_sha, cells):
    game_id = canonical_game_id(game_id)
    cutoff = datetime.fromisoformat(source_cutoff).replace(tzinfo=timezone.utc).isoformat()
    now = datetime.now(timezone.utc)
    if not stamp(cutoff) <= stamp(forecast_at) <= now < stamp(kickoff):
        raise ValueError("paired archival requires eligible pregame timing")
    common = dict(game_id=game_id, forecast_at=forecast_at, kickoff=kickoff,
                  source_cutoff=cutoff, input_hash=input_hash, code_sha=code_sha)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        pending = Path(handle.name)
    writer = None
    row_count = 0
    try:
        try:
            for method, scenario, seed, components in cells:
                execution_id = digest({**common, "method": method, "seed": seed})
                for player, (rush, rec) in components.items():
                    player_id = canonical_player_id(player)
                    n = len(paired_combined_draws(rush, rec))
                    metadata = dict(common, execution_id=execution_id, player_id=player_id,
                                    method=method, scenario=scenario, seed=seed, expected_trials=n)
                    table = pa.table({**{k: [v] * n for k, v in metadata.items()},
                                      "trial_id": range(n), "rushing_yards": pa.array(rush, type=pa.float64()),
                                      "receiving_yards": pa.array(rec, type=pa.float64())})
                    if writer is None:
                        writer = pq.ParquetWriter(pending, table.schema, compression="zstd")
                    writer.write_table(table)
                    row_count += n
        finally:
            if writer is not None:
                writer.close()
        if not row_count:
            raise ValueError("no eligible paired cells to archive")
        with pending.open("rb") as artifact:
            sha = hashlib.file_digest(artifact, "sha256").hexdigest()
        os.link(pending, path)
    finally:
        pending.unlink(missing_ok=True)
    return {"file": path.name, "sha256": sha, "rows": row_count, "code_sha": code_sha,
            "projection_ready": False}
