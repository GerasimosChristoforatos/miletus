"""The on-demand Monte Carlo in the app: light to offer, run in a worker process (miletus/mc_job.py)."""
import os


def test_counting_the_draws_does_not_build_the_monte_carlo_setup():
    """The Results page shows the time estimate (mc.estimated_seconds -> n_draws) for every run that has no band:
    counting the draws must not build the carbon-factor bootstrap (about 2.3 GB at its peak) in the app process."""
    import subprocess
    import sys
    code = ('from miletus import mc as MC\n'
            'n = MC.n_draws(); MC.estimated_seconds()\n'
            'assert MC.setup.cache_info().currsize == 0\n'
            'peak = int(open("/proc/self/status").read().split("VmHWM:")[1].split()[0]) // 1024\n'
            'print(n, peak)\n')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([sys.executable, '-c', code], cwd=root, capture_output=True, text=True, timeout=300,
                         env={**os.environ, 'PYTHONPATH': root})
    assert out.returncode == 0, out.stderr
    n, peak = map(int, out.stdout.split())
    assert n == 5000 and peak < 600
