"""Every setting moved to the NZ country pack is the paper's literal: same value and same Python type.

The fixture tests/fixtures/paper_v5.0.0/moved_constants.json holds repr(value) of each original literal,
read from the unchanged copy of the paper module (scripts/dev/move_constants_to_pack.py). repr()
distinguishes tuple/list, int/float and None, so equality of repr is equality of value and type."""
import json
import os

import pytest

import miletus.core  # noqa: F401  (puts the core on sys.path)
import _pack

FIX = os.path.join(os.path.dirname(__file__), 'fixtures', 'paper_v5.0.0', 'moved_constants.json')
MOVED = json.load(open(FIX))


@pytest.mark.parametrize('key', sorted(MOVED))
def test_pack_value_is_paper_literal(key):
    assert repr(_pack.get(key)) == MOVED[key]


def test_unknown_setting_is_refused_clearly():
    with pytest.raises(KeyError, match='not set in'):
        _pack.get('projection.NO_SUCH_SETTING')


def test_mutation_does_not_leak_between_reads():
    a = _pack.get('projection.COL_TYPOLOGIES')
    a['Detached'] = 'changed'
    assert _pack.get('projection.COL_TYPOLOGIES')['Detached'] != 'changed'
