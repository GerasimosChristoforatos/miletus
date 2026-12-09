"""Display bands (the paper's bands.DISPLAY merge) and the annual Monte Carlo band."""
import pandas as pd
import pytest

from miletus.config import RunConfig
from miletus.run import run
from miletus.views import display_bands


@pytest.mark.parametrize('cfg', [{}, dict(preset='pathway', preset_level='tl'), dict(levers={'L2': 'tl'})])
def test_display_bands_keep_totals(cfg):
    r = run(RunConfig(**cfg))
    d = display_bands(r.bands)
    assert abs(d['carbon_kt'].sum() - r.metrics['carbon_kt']) < 1e-9 * r.metrics['carbon_kt']
    assert abs(d['floor_area_Mm2'].sum() - r.metrics['floor_area_Mm2']) < 1e-9 * r.metrics['floor_area_Mm2']
    assert d['display'].is_unique


def test_display_bands_annual_by_year():
    r = run(RunConfig())
    d = display_bands(r.bands_annual).groupby('year')['carbon_kt'].sum()
    a = r.annual.set_index('year')['carbon_kt']
    assert ((d - a).abs() < 1e-9 * a).all()


def test_mc_band_annual_matches_file_and_run():
    import layout
    f = pd.read_csv(layout.data('pathways/montecarlo_annual.csv'), float_precision='round_trip')
    r = run(RunConfig(preset='pathway', preset_level='ambitious'))
    want = f[f['run'] == 'pathway_ambitious'].drop(columns='run').reset_index(drop=True)
    assert r.mc_band_annual.equals(want)
    assert list(r.mc_band_annual['year']) == list(range(2026, 2051))
    assert run(RunConfig(replacement='HIGH')).mc_band_annual is None
