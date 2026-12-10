"""Every package in requirements.txt is pinned to one exact version (==), so a redeploy installs what CI tested."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_every_requirement_is_pinned_exactly():
    with open(os.path.join(ROOT, 'requirements.txt')) as f:
        lines = [ln.split('#')[0].strip() for ln in f]
    reqs = [ln for ln in lines if ln]
    assert reqs and all('==' in r and not any(c in r for c in '<>~!*') for r in reqs), \
        [r for r in reqs if '==' not in r]
