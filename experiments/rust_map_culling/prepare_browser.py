"""Make local browser harness from user's existing checkout, no source redistribution."""
from pathlib import Path
import sys,zipfile,urllib.request
root=Path(sys.argv[1]).resolve()/ 'src'
here=Path(__file__).resolve().parent
with zipfile.ZipFile(here/'game_source.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in (root/'drift_with_me').rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc','.pyo'}:
            z.write(p,p.relative_to(root))
    for fname in ['adapter.py','browser_bench.py','benchmark_common.py']:
        z.write(here/fname,fname)
