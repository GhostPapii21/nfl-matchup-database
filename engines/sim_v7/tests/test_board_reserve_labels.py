from dashboard import extras as X
from engines.sim_v7 import cli


def test_every_board_reserve_label_counts_as_out_for_sim_v7():
    labels = set(X.RESERVE_LABELS.values()) | {"Reserve list", "Suspended"}
    assert {l.lower() for l in labels} <= cli.OUT_STATUSES
