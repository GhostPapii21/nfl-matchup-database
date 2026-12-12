"""Cheap checks of web theories on the same gap table: unders bias overall / on stars, receptions half-point juice."""
import numpy as np, pandas as pd
from analyze_gap import stat, D
out = {}
T = D[D.src == "fd_main_2sided"]
for mk in ["receiving_yards", "receptions"]:
    M = T[T.market == mk]
    out[f"{mk} all OVER"] = stat(M); out[f"{mk} all UNDER"] = stat(M, "under")
    hi = M[M.line >= (60 if mk == "receiving_yards" else 5.5)]
    out[f"{mk} star lines UNDER"] = stat(hi, "under")
    lo = M[M.line <= (25 if mk == "receiving_yards" else 2.5)]
    out[f"{mk} low lines UNDER"] = stat(lo, "under")
for k, v in out.items(): print(f"{k:<36} n={v['n']} hit={v['hit']} {v['hit_ci']} roi={v['roi']:+.3f} {v['roi_ci']} book={v.get('book_said')}")
