"""Timing of one full run, measured in a fresh Python process (cold: imports, projection, lever parameters, context,
run) and warm (a further lever setting on the cached context). Printed for the report; the bounds only catch a
large regression."""
import os
import subprocess
import sys

from conftest import REPO

CODE = """
import time
t0 = time.perf_counter()
from miletus.run import run
t1 = time.perf_counter()
run()
t2 = time.perf_counter()
run({'preset': 'pathway', 'preset_level': 'ambitious'})
t3 = time.perf_counter()
run({'completion_rate': 0.93})
t4 = time.perf_counter()
print(f'{t1 - t0:.3f} {t2 - t1:.3f} {t3 - t2:.4f} {t4 - t3:.3f}')
"""


def test_full_run_timing():
    r = subprocess.run([sys.executable, '-c', CODE], cwd=REPO, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=REPO))
    assert r.returncode == 0, r.stderr[-2000:]
    imp, cold, warm, new_state = (float(x) for x in r.stdout.split()[-4:])
    print(f'\nimport {imp:.2f} s; first full run {cold:.2f} s; lever run on cached context {warm * 1000:.1f} ms; '
          f'run with a new projection state (completion rate) {new_state:.2f} s')
    assert cold < 60 and warm < 2 and new_state < 60
