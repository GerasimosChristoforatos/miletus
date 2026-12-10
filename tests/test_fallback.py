"""The static fallback page (docs/fallback) shows the paper's locked numbers: rebuilt, its table is unchanged."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'scripts'))
import build_fallback  # noqa: E402


def test_fallback_numbers_match_the_locked_outputs(tmp_path):
    assert build_fallback.main(str(tmp_path)) == 0
    built = (tmp_path / '_numbers.md').read_text(encoding='utf-8')
    with open(os.path.join(REPO, 'docs', 'fallback', '_numbers.md'), encoding='utf-8') as f:
        assert built == f.read()
