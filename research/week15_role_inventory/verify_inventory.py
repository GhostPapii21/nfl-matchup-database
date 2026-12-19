"""Regression entry point: python verify_inventory.py /path/to/published-players.csv"""
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from role_inventory import UNMEASURED, label, run


def verify(source):
    here = Path(__file__).resolve().parent
    with TemporaryDirectory() as tmp:
        case = Path(tmp)
        inventory = case / "week15-proxy-roles.csv"
        receipt = case / "week15-proxy-roles-receipt.json"
        run(source, inventory, receipt)
        for target in (inventory, receipt):
            if target.read_bytes() != (here / target.name).read_bytes():
                raise AssertionError(f"{target.name} failed exact reproducibility")
    with (here / inventory.name).open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 344 and len({r["team"] for r in rows}) == 32
    assert all(r[k] == "unknown_no_direct_denominator" for r in rows for k in UNMEASURED)
    example = dict(pos="RB", g_l7="7", tgt_pg_l7="3", car_pg_l7="8",
                   n_targets_profile="20", deep_share_l7=".20", carry_share_l7=".7")
    assert len(label(example)["roles"].split(";")) == 3
    assert label(dict(example, g_l7="3"))["roles"] == ""
    assert label(dict(example, n_targets_profile="nan"))["roles"] == "backfield_volume_proxy"
    assert label(dict(example, pos="TE"))["rushing_gate"] == "not_applicable"
    print("PASS: CSV and receipt reproduced byte for byte; six coverage and role checks.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    verify(Path(sys.argv[1]))
