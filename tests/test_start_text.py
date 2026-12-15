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


def test_the_three_steps_and_the_cut_diagram_say_what_was_asked():
    assert [(h, t) for _, _, h, t in T.STEPS] == [
        ('Start', 'New Zealand’s housing stock and population trends from 2026.'),
        ('Change', 'Choose Policy Intervention Levers, how far (Moderate to Theoretical Limit) and how fast (full strength '
                   'by 2030, 2035 or 2045).'),
        ('See', 'Embodied carbon to 2050 against New Zealand housing’s share of the carbon budget.')]
    assert T.CUT_SENTENCE == 'Levers shrink the rectangle; the aim is to bring its corner below the red line.'


def test_the_cut_diagram_is_readable_by_screen_readers_in_both_layouts():
    import html
    import re
    for narrow in (False, True):
        svg = T.cut_svg(narrow)
        v = 'n' if narrow else 'w'
        assert f'role="img" aria-labelledby="cut-t-{v} cut-d-{v}"' in svg
        desc = html.unescape(re.search(rf'<desc id="cut-d-{v}">(.*?)</desc>', svg).group(1))
        for key, label in T.CUT_LABELS.items():
            assert label in desc, key                   # every visible label is also in the description
        shown = ' '.join(html.unescape(t) for t in re.findall(r'<text[^>]*>([^<]*)</text>', svg))
        for key in ('y', 'y_sub', 'x', 'within', 'note', 'avoid', 'switch', 'budget'):
            assert ' '.join(T.CUT_LABELS[key].split()) in ' '.join(shown.split()) or all(
                w in shown for w in T.CUT_LABELS[key].split()), key
        assert '× carbon per m²' in shown
        ids = re.findall(r'id="([^"]+)"', svg)
        assert all(i.endswith('-' + v) for i in ids) and len(ids) == len(set(ids))   # no id clash between the layouts


def test_the_budget_curve_has_constant_area_below_the_rectangle_corner():
    import re
    svg = T.cut_svg()
    rect = re.search(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)
    ox, top, w, h = map(float, rect.groups())
    oy = top + h
    pts = re.search(r'<path d="M([^"]+)" fill="none" stroke="#C9483F" stroke-width="2.5" stroke-dasharray="7 5"', svg)
    xy = [tuple(map(float, q.split(','))) for q in pts.group(1).split(' L')]
    areas = [(x - ox) * (oy - y) for x, y in xy]
    assert (max(areas) - min(areas)) / min(areas) < 5e-3   # one budget: the same area everywhere (0.1 px rounding)
    assert areas[0] < w * h                             # the rectangle's corner lies above the budget curve
