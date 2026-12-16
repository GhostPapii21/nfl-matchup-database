"""Usage: python verify_direct_opportunities.py /path/to/source-checkout"""
import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve(strict=True)
with TemporaryDirectory() as temp:
    subprocess.run([sys.executable, str(here / 'direct_opportunities.py'), str(root)], cwd=temp, check=True)
    for suffix in ('.csv', '-receipt.json'):
        name = 'week12-direct-opportunities' + suffix
        assert (Path(temp) / name).read_bytes() == (here / name).read_bytes(), name
with (here / 'week12-direct-opportunities.csv').open(newline='') as f:
    rows = list(csv.DictReader(f))
assert len({r['posteam'] for r in rows}) == 32
assert sum(int(r['raw_read_code_0']) for r in rows) == 15
assert all(int(r['contest_reception']) <= int(r['contest_opportunity']) for r in rows)
print('PASS: deterministic CSV/receipt and three coverage invariants')
