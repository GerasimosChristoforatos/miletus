"""Step 4c results layout: run names ('Reference', the published run's name, or 'Custom run N'), the compact settings
of a run (the (i) tooltip), and the full settings card."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import miletus.core  # noqa: E402,F401
import app as A  # noqa: E402
import content as T  # noqa: E402
from miletus.config import LEVERS, RunConfig  # noqa: E402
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


def test_a_scenario_name_needs_every_setting_of_the_scenario():
    """Step 4d: a run is named after a published scenario only if every setting equals it; the reporting window does
    not count. The Reference with a published absorption timing (a validated sensitivity) is a custom run."""
    assert T.scenario_name(RunConfig(window_end=2035)) == 'Reference'
    assert T.scenario_name(T.scenario_config('tl', window_end=2030)) == 'Theoretical Limit'
    assert T.scenario_name(RunConfig(levers={L: 'ambitious' for L in LEVERS})) == 'Ambitious Pathway'
    for cfg in (RunConfig(overbuild_absorption='by2030'), RunConfig(overbuild_absorption='never'),
                RunConfig(budget='AtP'), RunConfig(replacement='HIGH'), RunConfig(completion_rate=0.96),
                RunConfig(decarbonisation=False), RunConfig(levers={L: 'moderate' for L in LEVERS}, ramp='by2045'),
                RunConfig(levers={'L4': 'tl'}), RunConfig(user_budget_total_kt=3000, budget='user')):
        assert T.scenario_name(cfg) is None, cfg
    assert A.display_name(run(RunConfig(overbuild_absorption='by2030')), 2) == 'Custom run 2'


def test_settings_rows():
    names = __import__('levers').LEVER_NAMES
    ref = T.settings_rows(RunConfig())
    assert ref == [(f'{L} {n}', 'Reference') for L, n in names.items()]      # every lever, also at Reference
    rows = dict(T.settings_rows(RunConfig(levers={'L3': {'tl_share': 0.4}, 'L2': 0.3}, ramp=2040,
                                          overbuild_absorption='never', window_end=2035, budget='AtP')))
    assert rows['L3 ' + __import__('levers').LEVER_NAMES['L3']] == 'Custom: 40 % of the way to TL'
    assert rows['Levers at full strength'] == 'by 2040' and rows['Overbuild taken up'] == 'never'
    assert rows['Reporting window'] == '2026–2035' and rows['Budget'] == 'ability to pay'
    assert rows['L1 ' + names['L1']] == 'Reference' and len([k for k in rows if k[:1] == 'L' and k[1].isdigit()]) == 10


def test_page_has_the_settings_card_and_name():
    html = str(A.app_ui)
    assert 'id="settings_all"' in html and 'Settings of this run' in html


def test_settings_loaded_on_the_model_page_read_back_as_the_same_run():
    """The Results note 'Settings have changed since this run' compares the Model page's settings with the run's:
    a published scenario (or a custom run, or a link) loaded onto the page must read back as the same settings."""
    import mapping as M
    cfgs = [T.scenario_config(k, w) for k in ('reference', 'moderate', 'ambitious', 'tl') for w in (2035, 2050)]
    cfgs += [RunConfig(levers={'L3': {'tl_share': 0.4}, 'L2': 0.3}, ramp=2040, overbuild_absorption='never',
                       completion_rate=0.9, budget='AtP', window_end=2040)]
    for cfg in cfgs:
        vals, lam = M.inputs_from_config(cfg)
        back = RunConfig(**M.config_from_inputs({i: vals.get(i) for i in M.INPUTS}, lam, None))
        assert back.window_end == cfg.window_end and T.settings_key(back) == T.settings_key(cfg), cfg
