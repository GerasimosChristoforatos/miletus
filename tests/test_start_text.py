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


def test_getting_started_shows_the_full_diagram_unchanged_with_the_users_path_added():
    """1.4.1: the v1.3.1 drawing is kept as it was (moved down as one group); only the header line above the levers,
    the result box under step 5 (with an arrow from step 5) and the legend's height change."""
    import html
    import re
    plain, path = T.model_svg().split('\n'), T.model_svg(with_path=True).split('\n')
    dropped = [ln for ln in plain if ln not in path]
    assert len(dropped) == 4 and dropped[0].startswith('<svg ')     # the svg tag and the three legend entries only
    assert all(any(k in ln for k in ('>Avoid<', '>Switch<', '>Improve<')) for ln in dropped[1:])
    shown = ' '.join(html.unescape(t) for t in re.findall(r'>([^<>]+)<', T.model_svg(with_path=True)))
    assert T.MODEL_PATH_CHOOSE == ('You choose: which levers, how far (Moderate \u2192 Theoretical Limit), how fast '
                                   '(full strength by 2030, 2035 or 2045)')
    assert T.MODEL_PATH_RESULT == ('Result: embodied carbon 2026\u20132050 against the budget share you pick (LoE, '
                                   'budget-use year, uncertainty)')
    assert ' '.join(shown.split()).count(' '.join(T.MODEL_PATH_CHOOSE.split(': ', 1)[1].split())) == 1
    assert ' '.join(T.MODEL_PATH_RESULT.split(': ', 1)[1].split()) in ' '.join(shown.split())
    assert T.MODEL_PATH_CHOOSE in html.unescape(path[0]) and T.MODEL_PATH_RESULT in html.unescape(path[0])  # name
    added = [ln for ln in path if ln not in plain]
    box = [ln for ln in added if ln.startswith('<rect') and 'stroke="#1A1A1A" stroke-width="2.5"' in ln]
    assert len(box) == 1 and 'fill="#FFFFFF"' in box[0]                                   # one box, ink outline
    assert sum('marker-end="url(#arr)"' in ln for ln in added) == 1                      # one arrow, from step 5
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


def test_the_cut_diagram_is_half_the_diagram_wide_and_its_avoid_label_clears_the_arrowhead():
    import re
    svg = T.cut_svg()
    W = float(re.search(r'viewBox="0 0 ([\d.]+) ', svg).group(1))
    assert W == 700                                     # drawn for about 620 px (.cut-plot), text 14-16 units
    ay = float(re.search(r'<line x1="[\d.]+" y1="([\d.]+)" x2="[\d.]+" y2="[\d.]+" stroke="#C16131"', svg).group(1))
    base = float(re.search(r'<text x="[\d.]+" y="([\d.]+)" font-size="16"[^>]*>Avoid', svg).group(1))
    # Inter's descender is 0.24 em; the arrowhead is 7 stroke widths (4) wide, centred on the arrow
    assert base + 0.24 * 16 < ay - 3.5 * 4 - 2
