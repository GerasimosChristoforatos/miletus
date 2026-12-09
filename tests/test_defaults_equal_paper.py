"""All defaults equal the paper: every published run that RunConfig can express reproduces pathways/runs.csv exactly
(every column of the run's metrics, as the paper writes them), and the lambda sweep reproduces lambda_sweep.csv."""
import pandas as pd
import pytest

import paper
from miletus.config import RunConfig
from miletus.run import run

RUNS = paper.read('pathways/runs.csv')
# paper runs outside the five beta options (special TL sensitivities; the VHIGH replacement variant)
NOT_OPTIONS = {'TL-from2027', 'TL-reoccupation-fast', 'TL-L1-by-age', 'TL-L10-all-classes', 'TL-L10-share-100'}


def config_of(name, scenario):
    if scenario == 'VHIGH' or name in NOT_OPTIONS:
        return None
    rep = dict(replacement=scenario) if scenario != 'REF' else {}
    if name in ('REF', 'LOW', 'HIGH'):
        return RunConfig(**rep)
    if name == 'TL':
        return RunConfig(preset='pathway', preset_level='tl', **rep)
    parts = name.split('-')
    what, level = parts[0], parts[1]
    ramp = dict(ramp=parts[2]) if len(parts) == 3 else {}
    if what.startswith('L'):
        return RunConfig(levers={what: level}, **ramp, **rep)
    return RunConfig(preset=what, preset_level=level, **ramp, **rep)


CASES = [(r['run'], r['scenario']) for _, r in RUNS.iterrows() if config_of(r['run'], r['scenario']) is not None]


def test_case_count():
    # 61 published runs: 5 special TL sensitivities and the 4 VHIGH runs are outside the options
    assert len(RUNS) == 61 and len(CASES) == 52


@pytest.mark.parametrize('name,scenario', CASES)
def test_published_run_reproduced_exactly(name, scenario):
    r = run(config_of(name, scenario))
    row = RUNS[(RUNS['run'] == name) & (RUNS['scenario'] == scenario)].iloc[0]
    cols = [c for c in RUNS.columns if c in r.metrics]
    assert len(cols) >= 40
    assert paper.differences(row, r.metrics, cols) == []
    assert r.ar_budget_changed is False


SWEEP = paper.read('pathways/lambda_sweep.csv')


@pytest.mark.parametrize('i', range(len(SWEEP)))
def test_lambda_sweep_reproduced_exactly(i):
    row = SWEEP.iloc[i]
    level = 'tl' if pd.isna(row['lam']) else float(row['lam'])        # the sweep's last row per lever is TL
    r = run(RunConfig(levers={row['lever']: level}))
    cols = ['carbon_kt', 'LoE_AR', 'LoE_AtP', 'floor_area_Mm2']
    assert paper.differences(row, r.metrics, cols) == []
