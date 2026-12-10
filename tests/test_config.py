"""Invalid inputs are refused with a clear message; the RunConfig defaults are the paper's (the NZ pack)."""
import pydantic
import pytest

import miletus.core  # noqa: F401
import _pack
from miletus.config import RunConfig


@pytest.mark.parametrize('kwargs,message', [
    (dict(completion_rate=1.2), 'less than or equal to 1'),
    (dict(completion_rate=0.5), 'greater than or equal to 0.85'),
    (dict(completion_lag_months=-1), 'greater than or equal to 0'),
    (dict(completion_lag_months=40), 'less than or equal to 24'),
    (dict(ramp=2027), 'between 2028 and 2050'),
    (dict(ramp='soon'), 'ramp'),
    (dict(replacement='VERYHIGH'), "'LOW', 'REF', 'HIGH', 'VHIGH' or 'CONST'"),
    (dict(levers={'L11': 'ambitious'}), 'L11'),
    (dict(levers={'L2': 'extreme'}), 'L2'),
    (dict(levers={'L2': 1.5}), 'between 0 (Reference) and 1 (Ambitious)'),
    (dict(levers={'L2': True}), 'not true/false'),
    (dict(factor_multipliers={'Detached': {'A1-A3': 0}}), 'greater than or equal to 0.25'),
    (dict(factor_multipliers={'Castle': {'A1-A3': 1.1}}), 'Castle'),
    (dict(factor_multipliers={'Detached': {'C1-C4': 1.1}}), 'C1-C4'),
    (dict(budget='GDP'), "'AR', 'AtP' or 'user'"),
    (dict(preset='S4'), 'S4'),
    (dict(preset_level='tl'), 'preset_level is set but preset is none'),
    (dict(replacement_rate=0.001), 'Extra inputs are not permitted'),
])
def test_invalid_input_refused_with_message(kwargs, message):
    with pytest.raises(pydantic.ValidationError) as e:
        RunConfig(**kwargs)
    assert message in str(e.value)


def test_defaults_are_the_nz_pack_values():
    d = RunConfig()
    assert d.completion_rate == _pack.get('projection.COMPLETION_RATE')
    assert d.completion_lag_months == _pack.get('projection.COMPLETION_LAG_MONTHS')
    assert d.lever_levels() == {} and d.ramp_name() is None and d.ar_recompute_reasons() == []


def test_every_field_has_help_text():
    for name, f in RunConfig.model_fields.items():
        assert f.description and len(f.description) > 20, name
