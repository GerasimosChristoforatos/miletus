"""Step 4c results layout: run names ('Reference', the published run's name, or 'Custom run N'), the compact settings
of a run (the (i) tooltip), and the full settings card."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import miletus.core  # noqa: E402,F401
import app as A  # noqa: E402
import content as T  # noqa: E402
from miletus.config import RunConfig  # noqa: E402
from miletus.run import run  # noqa: E402


def test_published_names():
    assert T.published_name('REF') == 'Reference'
    assert T.published_name('pathway-moderate') == 'Moderate Pathway'
    assert T.published_name('pathway-ambitious-by2045') == 'Ambitious Pathway, by 2045'
    assert T.published_name('TL') == 'Theoretical Limit (TL)'
    assert T.published_name('S2-tl') == 'S2 Switch, TL'
    assert T.published_name('L4-ambitious').startswith('L4 ') and T.published_name('L4-ambitious').endswith('Ambitious')


def test_display_names():
    assert A.display_name(run()) == 'Reference'
    assert A.display_name(run(RunConfig(preset='pathway', preset_level='moderate'))) == 'Moderate Pathway'
    assert A.display_name(run(RunConfig(levers={'L3': {'tl_share': 0.4}})), 3) == 'Custom run 3'
    assert A.display_name(run(RunConfig(overbuild_absorption=2040)), 1) == 'Custom run 1'


def test_settings_rows():
    assert T.settings_rows(RunConfig()) == []
    rows = dict(T.settings_rows(RunConfig(levers={'L3': {'tl_share': 0.4}, 'L2': 0.3}, ramp=2040,
                                          overbuild_absorption='never', window_end=2035, budget='AtP')))
    assert rows['L3 ' + __import__('levers').LEVER_NAMES['L3']] == 'Custom: 40 % of the way to TL'
    assert rows['Levers at full strength'] == 'by 2040' and rows['Overbuild taken up'] == 'never'
    assert rows['Reporting window'] == '2026–2035' and rows['Budget'] == 'ability to pay'


def test_page_has_the_settings_card_and_name():
    html = str(A.app_ui)
    assert 'id="settings_all"' in html and 'Settings of this run' in html
