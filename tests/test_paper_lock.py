"""Byte-level regression lock against the paper (housing-carbon-pathways-nz v5.0.0 tests/regression_lock.json).

Runs Building_factors, projection, Sensitivity and pathways from miletus/core (about 45 s) and requires every
locked file they produce to have the paper's SHA-256 (the paper's digest rule; see scripts/paper_lock.py).
The other locked files come from paper steps that Miletus does not run (Diagnostics, tools/*); the
offline AESA and Monte Carlo steps are checked by scripts/build_precomputed_nz.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import paper_lock  # noqa: E402

EXPECTED_MATCHES = 26


def test_paper_byte_lock(capsys):
    rc = paper_lock.main([])
    out = capsys.readouterr().out
    assert 'DIFFERENT' not in out, out
    assert f'produced and matching: {EXPECTED_MATCHES};' in out, out
    assert rc == 0
