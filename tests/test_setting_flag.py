"""Validated vs exploratory setting (Step 4b): a run is 'validated' only when it is one of the published runs with
every other option at its default; anything else (a custom or blended lever level, an option outside the tested
range, a Miletus option, an unpublished combination) is 'exploratory', with the reasons."""
from pathlib import Path

import pandas as pd
import pytest

from miletus import flags as FL
from miletus.config import RunConfig
from miletus.run import run

FIXTURE = Path(__file__).parent / 'fixtures' / 'paper_v5.0.0' / 'pathways' / 'runs.csv'
# Sensitivity rows of the paper that need parameters Miletus does not expose: not reachable, so not listed.
UNREACHABLE = {('TL-L1-by-age', 'REF'), ('TL-L10-all-classes', 'REF'), ('TL-L10-share-100', 'REF'),
               ('TL-reoccupation-fast', 'REF')}


def test_published_runs_match_the_paper():
    paper = set(map(tuple, pd.read_csv(FIXTURE)[['run', 'scenario']].to_numpy()))
    assert paper - FL.published_runs() == UNREACHABLE
    assert FL.published_runs() - paper == set()


@pytest.mark.parametrize('kw', [
    {},
    {'levers': {'L2': 'ambitious'}},
    {'levers': {'L3': 'tl'}},
    {'levers': {'L3': {'tl_share': 1.0}}},          # the TL end of the blend is the TL run itself
    {'replacement': 'HIGH'},
    {'preset': 'pathway'},
    {'ramp': 'by2045'},
])
def test_validated(kw):
    r = run(RunConfig(**kw))
    assert (r.setting, r.setting_reasons) == ('validated', [])


@pytest.mark.parametrize('kw, reason', [
    ({'levers': {'L3': {'tl_share': 0.4}}}, 'custom lever setting'),
    ({'levers': {'L2': 0.3}}, 'custom lever setting'),
    ({'completion_rate': 0.95}, ''),
    ({'levers': {'L2': 'ambitious'}, 'replacement': 'HIGH'}, 'combination'),
    ({'ramp': 2040}, ''),
])
def test_exploratory(kw, reason):
    r = run(RunConfig(**kw))
    assert r.setting == 'exploratory' and r.setting_reasons
    assert any(reason in x for x in r.setting_reasons)


def test_flags_dict_unchanged_by_the_setting():
    """The run record's flags (pinned by tests/test_flags.py) are not touched; the setting is a separate field."""
    r = run(RunConfig(levers={'L3': {'tl_share': 0.4}}))
    assert 'setting' not in r.flags
