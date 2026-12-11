"""Downloads of one run: the results CSVs (every field, diagnostics included) and the run record (settings, model
version, data version, flags), so that a result can be traced and re-run."""
from __future__ import annotations

import datetime as _dt
import functools
import hashlib
import json
import os
import subprocess
from decimal import Decimal

import pandas as pd

import miletus
import miletus.core  # noqa: F401
import _paths
import runprofile

from miletus.run import RunResult

PAPER = dict(repository='GerasimosChristoforatos/housing-carbon-pathways-nz', version=runprofile.MODEL_VERSION,
             commit='f8d21fb7b47f6e764067f0774b7be8b3b3a786ca',
             tag='model_v5.0.0', note='tag model_v5.0.0 points to this commit (docs/DECISIONS.md D1)')
DATA_FROZEN = '2026-11-22'      # packs/nz/README.md: the frozen inputs of 22 November 2026


@functools.lru_cache(maxsize=1)
def miletus_version():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        sha = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True,
                             timeout=5).stdout.strip()
        dirty = subprocess.run(['git', 'status', '--porcelain', '--', 'miletus', 'packs', 'precomputed'], cwd=root,
                               capture_output=True, text=True, timeout=5).stdout.strip()
        return (sha + (' (local changes)' if dirty else '')) or 'unknown'
    except (OSError, subprocess.SubprocessError):
        return 'unknown'


@functools.lru_cache(maxsize=1)
def data_sha256():
    """One SHA-256 over every file of the pack's data folder (path and bytes, sorted by path)."""
    root = _paths.DATA_DIR
    if not os.path.isdir(root):
        raise RuntimeError(f'data_sha256: no pack data folder at {root}')
    h = hashlib.sha256()
    for dirpath, _, files in sorted(os.walk(root)):
        for f in sorted(files):
            p = os.path.join(dirpath, f)
            h.update(os.path.relpath(p, root).replace(os.sep, '/').encode())
            with open(p, 'rb') as fh:
                h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()


def _plain(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, dict):
        return {k: _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(v) for v in o]
    if hasattr(o, 'item'):
        return o.item()
    return o


def settings(cfg) -> dict:
    """Every RunConfig field, as RunConfig(**settings) takes it back (the run can be repeated from the record)."""
    d = cfg.model_dump(mode='json', by_alias=True)
    if d.get('preset') == 'none':
        d.pop('preset_level', None)      # RunConfig refuses a preset level without a preset
    return d


def run_record(r: RunResult, user_budget_file: dict | None = None) -> dict:
    """The run record. user_budget_file: the uploaded budget file (budget_file.attachment: name, SHA-256 and the file
    itself, base64), kept with the record when the run uses it."""
    rec = _run_record(r)
    if r.config.budget == 'user':
        from miletus import window as W
        rec['user_budget'] = _plain(dict(
            source='total, spread evenly' if r.config.user_budget_total_kt is not None else 'by year (file)',
            kt_by_year={int(y): float(v) for y, v in W.user_budget_annual(r.config).items()},
            reporting_window=f'2026-{W.view(r)["end"]}', B_user_kt=W.view(r)['B_kt']['user'],
            LoE_user=W.view(r)['LoE']['user'],
            file=user_budget_file if r.config.user_budget_kt is not None else None))
    return rec


def _run_record(r: RunResult) -> dict:
    return _plain(dict(
        created_utc=_dt.datetime.now(_dt.timezone.utc).isoformat(timespec='seconds'),
        run_label=r.run_label,
        settings=settings(r.config),
        model=dict(paper=PAPER, miletus=miletus_version(), miletus_release=miletus.__version__),
        data=dict(pack=_paths.PACK, frozen=DATA_FROZEN,
                  sha256=data_sha256()),
        flags=r.flags,
        headline=_headline(r),
    ))


def _headline(r: RunResult) -> dict:
    """The run's headline over its reporting window (window.view: for 2050 the published metrics, unchanged)."""
    from miletus import window as W
    v = W.view(r)
    return dict(reporting_window=f'2026-{v["end"]}', carbon_kt=v['carbon_kt'], LoE_AR=v['LoE']['AR'],
                LoE_AtP=v['LoE']['AtP'], budget_view=r.budget)


def run_record_json(r: RunResult, user_budget_file: dict | None = None) -> str:
    return json.dumps(run_record(r, user_budget_file), indent=2, ensure_ascii=False)


def _end(r, end):
    return end or getattr(r.config, 'window_end', 2050)


def csv_header(r: RunResult, end: int | None = None, what: str = 'results') -> str:
    """The first line of every CSV download: the release, the run and its reporting window (D41)."""
    from miletus import window as W
    end = _end(r, end)
    line = (f'# Miletus NZ {miletus.__version__}, {what} of run {r.run_label}: reporting window 2026-{end}; '
            f'every value covers these years only.')
    if end != 2050:
        line += (' Reported for 2026-2050 only, so left out: ' + ', '.join(W.WHOLE_PERIOD_ONLY) + '.')
    return line + '\n'


def results_csv(r: RunResult, end: int | None = None) -> str:
    """Every result over the reporting window (one row; window.results: for 2050 every metrics field, the paper's
    runs.csv columns), after the header line."""
    from miletus import window as W
    return csv_header(r, end) + pd.DataFrame([W.results(r, _end(r, end))]).to_csv(index=False)


def annual_csv(r: RunResult, end: int | None = None) -> str:
    """The run's annual table, the window's years only."""
    from miletus import window as W
    return csv_header(r, end, 'annual results') + W.in_window(r.annual, _end(r, end)).to_csv(index=False)


def bands_csv(r: RunResult, end: int | None = None) -> str:
    """The demand bands by year, the window's years only."""
    from miletus import window as W
    end = _end(r, end)
    return csv_header(r, end, 'demand bands by year') + W.window_bands(r.bands_annual, end).to_csv(index=False)
