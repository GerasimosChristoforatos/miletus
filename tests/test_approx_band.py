"""D35: approximate bands are shown only for a sub-case that passed the rule fixed before validation. The committed
validation result must follow that rule from its own numbers, and the gate must give no band where nothing passed."""
import json
import os

from miletus import approx_band as AB
from miletus.config import RunConfig
from miletus.run import run

HERE = os.path.dirname(os.path.abspath(__file__))


def test_validation_flags_follow_the_rule():
    v = json.load(open(os.path.join(HERE, '..', 'precomputed', 'nz', 'validation', 'approx_validation.json')))
    assert v['rule'] == dict(median_max=0.05, max_max=0.15)
    for k, c in v['subcases'].items():
        ok = all(c['stats'][m]['median'] <= 0.05 and c['stats'][m]['max'] <= 0.15 for m in ('cumulative', 'annual'))
        assert c['shown'] == ok, k
    assert v['any_shown'] == any(c['shown'] for c in v['subcases'].values())


def test_gate_gives_no_band_where_nothing_passed():
    v = AB.validation()
    cfg = RunConfig(levers={'L1': 'moderate', 'L2': 'tl'})
    if not v['subcases']['multi_2_4']['shown']:
        assert AB.band(cfg, run(cfg)) is None
