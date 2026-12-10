"""The app (app/): every input is mapped, the app's run reproduces the paper, and the app starts.

The app turns its inputs into a run only through app/mapping.py (config_from_inputs, then RunConfig, then run), so
these tests call that same path with the values the page holds.
"""
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

import paper
from miletus.config import LEVERS, RunConfig
from miletus.run import run
from test_constant_rate import LOW_RATE, exact_pct, same

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(REPO, 'app')
sys.path.insert(0, APP_DIR)
import mapping as M  # noqa: E402

RUNS = paper.read('pathways/runs.csv')
# classes the page's input bindings carry (Shiny 1.9): every element with one of these is an input
INPUT_CLASS = re.compile(r'\b(shiny-input-(radiogroup|number|text|select|checkbox|file)|js-range-slider|form-check-input'
                         r'|action-button)\b')


def page_input_ids():
    import importlib.util
    spec = importlib.util.spec_from_file_location('miletus_app', os.path.join(APP_DIR, 'app.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    html = str(mod.app_ui)
    ids = set()
    for attrs in re.findall(r'<(?:input|select|div|button|textarea)\b([^>]*)>', html):
        i, c = re.search(r'\bid="([^"]+)"', attrs), re.search(r'\bclass="([^"]+)"', attrs)
        if i and c and INPUT_CLASS.search(c.group(1)):
            ids.add(i.group(1))
    return ids, mod


def app_run(inp, lam_override=None):
    return run(RunConfig(**M.config_from_inputs(inp, lam_override)))


def paper_row(name, scenario='REF'):
    return RUNS[(RUNS['run'] == name) & (RUNS['scenario'] == scenario)].iloc[0]


# ---- every input maps to a RunConfig field; nothing left unmapped ----

def test_every_page_input_is_mapped_or_a_control():
    ids, _ = page_input_ids()
    assert len(ids) > 40
    assert ids - set(M.INPUTS) - set(M.CONTROLS) == set(), 'inputs on the page that set nothing'
    assert set(M.INPUTS) - ids == set(), 'mapped inputs missing from the page'
    assert set(M.CONTROLS) - ids == set(M.SERVER_RENDERED), 'controls missing from the page'
    assert set(M.INPUTS).isdisjoint(M.CONTROLS)


def test_every_mapping_target_is_a_runconfig_field():
    fields = set(RunConfig.model_fields)
    assert set(M.INPUTS.values()) <= fields
    assert set(M.VIA_LEVERS) <= fields


def test_every_runconfig_field_is_reachable_from_the_page():
    assert set(RunConfig.model_fields) == set(M.INPUTS.values()) | set(M.VIA_LEVERS)


def test_config_uses_only_mapped_inputs():
    """config_from_inputs reads no input outside INPUTS."""
    class Only(dict):
        def __getitem__(self, k):
            assert k in M.INPUTS, k
            return dict.__getitem__(self, k)
    M.config_from_inputs(Only(M.defaults()))
    inp = {**M.defaults(), 'replacement': 'CONST', 'ramp_choice': 'year',
           **{f'lv_{L}': 'custom' for L in LEVERS}}
    M.config_from_inputs(Only(inp))


# ---- the app's run reproduces the paper ----

def test_app_defaults_reproduce_ref_exactly():
    r = app_run(M.defaults())
    assert RunConfig(**M.config_from_inputs(M.defaults())) == RunConfig()
    row = paper_row('REF')
    cols = [c for c in RUNS.columns if c in r.metrics]
    assert len(cols) >= 40
    assert paper.differences(row, r.metrics, cols) == []
    same(r, run(RunConfig()))
    assert r.flags['ar_budget_changed'] is False


@pytest.mark.parametrize('name,levels', [
    ('pathway-ambitious', {L: 'ambitious' for L in LEVERS}),
    ('pathway-moderate', {L: 'moderate' for L in LEVERS}),
    ('TL', {L: 'tl' for L in LEVERS}),
    ('L3-ambitious', {'L3': 'ambitious'}),
])
def test_app_lever_settings_reproduce_paper_runs(name, levels):
    """A preset button sets the lever controls; the run they give is the paper's."""
    inp = {**M.defaults(), **{f'lv_{L}': v for L, v in levels.items()}}
    r = app_run(inp)
    row = paper_row(name)
    cols = [c for c in RUNS.columns if c in r.metrics]
    assert paper.differences(row, r.metrics, cols) == []


def test_constant_rate_as_text_reproduces_low_exactly():
    text = exact_pct(LOW_RATE)                       # as a person types it, in % of the stock per year
    inp = {**M.defaults(), 'replacement': 'CONST', 'const_rate': f' {text} '}
    cfg = M.config_from_inputs(inp)
    assert cfg['constant_rate_pct'] == text and isinstance(cfg['constant_rate_pct'], str)
    r = app_run(inp)
    same(r, run(RunConfig(replacement='LOW')))
    row = paper_row('LOW', 'LOW')
    cols = [c for c in RUNS.columns if c in r.metrics and c not in ('run', 'scenario')]
    assert paper.differences(row, r.metrics, cols) == []


# ---- the app starts (smoke) ----

def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def test_app_starts_and_serves_the_page():
    _, mod = page_input_ids()
    assert mod.app is not None
    port = free_port()
    proc = subprocess.Popen([sys.executable, '-m', 'shiny', 'run', 'app/app.py', '--port', str(port)],
                            cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        page = None
        for _ in range(120):
            if proc.poll() is not None:
                break
            try:
                page = urllib.request.urlopen(f'http://127.0.0.1:{port}/', timeout=2).read().decode()
                break
            except OSError:
                time.sleep(0.25)
        assert page is not None, 'the app did not start'
        assert 'Miletus NZ (beta)' in page and 'Model and levers' in page      # Step 4b: edition name
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/plotly/plotly.min.js', timeout=5) as js:
            assert js.status == 200 and len(js.read()) > 1_000_000
    finally:
        proc.terminate()
        out, _ = proc.communicate(timeout=10)
    assert 'Traceback' not in out, out
