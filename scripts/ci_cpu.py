"""Print the runner's CPU and whether it is at the paper's reference level (miletus/cpu.py, decision D18).
In GitHub Actions it also writes capable=true|false to $GITHUB_OUTPUT. Exits 0 either way."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from miletus import cpu  # noqa: E402

print(cpu.report())
capable = cpu.reference_capable()
out = os.environ.get('GITHUB_OUTPUT')
if out:
    with open(out, 'a') as fh:
        fh.write(f"capable={'true' if capable else 'false'}\n")
if not capable:
    print('::notice::This runner has no AVX-512: the exact paper locks are not judged on this attempt (D18).')
