"""The Getting Started page states two results in words (app/content.py START_TEXT); they must stay true of the model:
"exceeds its acquired-rights budget almost sixfold" (Reference) and "even the theoretical limit only just fits" (TL).
The schematic names every lever as the app does."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / 'app'
sys.path.insert(0, str(APP))

import content as T                                     # noqa: E402
from miletus.config import LEVERS, RunConfig            # noqa: E402
from miletus.run import run                             # noqa: E402


def test_the_words_match_the_reference_and_the_theoretical_limit():
    assert 'almost sixfold' in T.START_TEXT and 'only just fits' in T.START_TEXT
    ref = run(RunConfig()).metrics['LoE_AR']
    tl = run(RunConfig(levers={L: 'tl' for L in LEVERS})).metrics['LoE_AR']
    assert 5.5 <= ref < 6.0                   # almost sixfold
    assert 0.9 <= tl <= 1.0                   # fits, only just


def test_the_schematic_names_every_lever_once_at_one_stage():
    import miletus.core  # noqa: F401
    import levers as LV
    svg = T.model_svg()
    placed = [L for ids in T.LEVER_STAGE for L in ids]
    assert sorted(placed) == sorted(LEVERS)
    for L in LEVERS:
        assert svg.count(f'>{L} {LV.LEVER_NAMES[L]}<') == 1
