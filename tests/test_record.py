"""The run record: a run can be repeated exactly from its record; the downloads carry every field."""
import io
import json

import pandas as pd
import pytest

from miletus import record as R
from miletus.config import RunConfig
from miletus.run import run

CONFIGS = [
    {},
    dict(replacement='CONST', constant_rate_pct='0.0589'),
    dict(preset='pathway', preset_level='ambitious', ramp=2040),
    {'levers': {'L2': 'tl', 'L5': 0.3}, 'factor_multipliers': {'Detached': {'A4-A5': 1.2}}, 'budget': 'AtP'},
    dict(decarbonisation=False, completion_rate=0.95, completion_lag_months=12),
]


@pytest.mark.parametrize('cfg', CONFIGS)
def test_record_reruns_exactly(cfg):
    r = run(RunConfig(**cfg))
    rec = json.loads(R.run_record_json(r))
    r2 = run(RunConfig(**rec['settings']))
    assert r2.config == r.config
    assert r2.metrics == r.metrics or pd.DataFrame([r2.metrics]).equals(pd.DataFrame([r.metrics]))
    assert rec['flags'] == json.loads(json.dumps(R._plain(r.flags)))


def test_record_versions():
    rec = R.run_record(run(RunConfig()))
    assert rec['model']['paper']['version'] == '5.0.0'
    assert rec['model']['paper']['commit'].startswith('f8d21fb')
    assert len(rec['data']['sha256']) == 64
    assert rec['data']['sha256'] != 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'   # not empty


def test_constant_rate_recorded_as_text():
    rec = R.run_record(run(RunConfig(replacement='CONST', constant_rate_pct='0.1')))
    assert rec['settings']['constant_rate_pct'] == '0.1'


def test_results_csv_has_every_field():
    r = run(RunConfig())
    d = pd.read_csv(io.StringIO(R.results_csv(r)), comment='#')
    assert list(d.columns) == list(r.metrics)
    assert R.results_csv(r).startswith('# Miletus NZ ') and 'reporting window 2026-2050' in R.results_csv(r)
    assert len(pd.read_csv(io.StringIO(R.annual_csv(r)), comment='#')) == 25
