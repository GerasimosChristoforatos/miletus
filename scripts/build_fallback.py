"""The numbers and figures of the static fallback page (docs/fallback/index.qmd), from the paper's locked outputs only.

Reads three published files and refuses to write anything unless each has its locked SHA-256:
- tests/fixtures/paper_v5.0.0/pathways/runs.csv and bands_annual.csv (regression_lock.json, 'deterministic');
- precomputed/nz/data/pathways/montecarlo_summary.csv (the paper's Monte Carlo summary; precomputed/nz/MANIFEST.csv).

Writes docs/fallback/_numbers.md (the key numbers of the four published scenarios) and two SVG figures. Nothing is
computed beyond selecting rows, summing the published annual bands by year (they sum to the published totals; checked
here) and formatting. Run: python scripts/build_fallback.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
import pandas as pd  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(REPO, 'tests', 'fixtures', 'paper_v5.0.0')
OUT = os.path.join(REPO, 'docs', 'fallback')
MC_SUMMARY = os.path.join(REPO, 'precomputed', 'nz', 'data', 'pathways', 'montecarlo_summary.csv')
THIN = ' '

# (paper run in runs.csv, run in montecarlo_summary.csv, name, palette key in app/palette.toml [runs])
SCENARIOS = (('REF', 'REF', 'Reference', 'reference'),
             ('pathway-moderate', 'pathway_moderate', 'Moderate Pathway', 'moderate'),
             ('pathway-ambitious', 'pathway_ambitious', 'Ambitious Pathway', 'ambitious'),
             ('TL', 'TL', 'Theoretical Limit', 'theoretical_limit'))


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def check_locked():
    lock = json.load(open(os.path.join(FIX, 'regression_lock.json')))['deterministic']
    for rel in ('pathways/runs.csv', 'pathways/bands_annual.csv'):
        if sha(os.path.join(FIX, rel)) != lock[rel]:
            raise SystemExit(f'build_fallback: {rel} differs from the locked paper output; nothing written.')
    manifest = {r['file']: r['sha256'] for r in csv.DictReader(open(os.path.join(REPO, 'precomputed', 'nz',
                                                                                  'MANIFEST.csv')))}
    if sha(MC_SUMMARY) != manifest['data/pathways/montecarlo_summary.csv']:
        raise SystemExit('build_fallback: montecarlo_summary.csv differs from the published file; nothing written.')


def colours():
    import tomllib
    with open(os.path.join(REPO, 'app', 'palette.toml'), 'rb') as f:
        return tomllib.load(f)['runs']


def num(x, d=0):
    return f'{x:,.{d}f}'.replace(',', THIN)


def main(out=OUT):
    check_locked()
    runs = pd.read_csv(os.path.join(FIX, 'pathways', 'runs.csv'), float_precision='round_trip')
    bands = pd.read_csv(os.path.join(FIX, 'pathways', 'bands_annual.csv'), float_precision='round_trip')
    mc = pd.read_csv(MC_SUMMARY, float_precision='round_trip')
    runs = runs[runs['scenario'] == 'REF']            # the main analysis (the sensitivity cases repeat the names)
    col = colours()
    rows, annual = [], {}
    for run, mc_run, name, key in SCENARIOS:
        r = runs[runs['run'] == run]
        if len(r) != 1:
            raise SystemExit(f'build_fallback: expected one row for {run}, found {len(r)}.')
        r = r.iloc[0]
        a = bands[(bands['run'] == run) & (bands['scenario'] == 'REF')].groupby('year')['carbon_kt'].sum()
        if abs(a.sum() - r['carbon_kt']) > 1e-9 * r['carbon_kt']:
            raise SystemExit(f'build_fallback: the annual bands of {run} do not sum to its published total.')
        annual[name] = (a, col[key])
        q = mc[mc['run'] == mc_run].set_index('quantity')
        rows.append(dict(name=name, r=r, q=q, colour=col[key]))

    os.makedirs(out, exist_ok=True)
    lines = ['| Scenario | Embodied carbon 2026–2050 (kt CO2e) | 90 % range | LoE, acquired rights | '
             'LoE, ability to pay | Floor area built (million m²) |',
             '|---|--:|--:|--:|--:|--:|']
    for x in rows:
        r, q = x['r'], x['q']
        lines.append(f"| {x['name']} | {num(r['carbon_kt'])} | {num(q.loc['carbon_kt', 'p5'])}–"
                     f"{num(q.loc['carbon_kt', 'p95'])} | {r['LoE_AR']:.2f} | {r['LoE_AtP']:.1f} | "
                     f"{r['floor_area_Mm2']:.1f} |")
    b = rows[0]['r']
    lines += ['', f"The carbon budget of New Zealand new housing for 2026–2050 is {num(b['B_AR_kt'])} kt CO2e under "
                  f"acquired rights and {num(b['B_AtP_kt'])} kt CO2e under ability to pay. LoE (level of exceedance) "
                  'is the carbon divided by the budget: below 1 is within it. The 90 % range is the 5th to 95th '
                  'percentile of the published Monte Carlo (5 000 draws).']
    with open(os.path.join(out, '_numbers.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')

    plt.rcParams.update({'svg.hashsalt': 'miletus', 'font.size': 10, 'axes.spines.top': False,
                         'axes.spines.right': False})
    meta = {'Date': None, 'Creator': 'scripts/build_fallback.py'}

    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for name, (a, c) in annual.items():
        ax.plot(a.index, a.values, color=c, lw=2.2, label=name)
    ax.set_xlabel('Year')
    ax.set_ylabel('Embodied carbon (kt CO2e per year)')
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: num(v)))
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, ncol=2)
    ax.grid(axis='y', color='#E0E0E0', lw=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig_annual.svg'), metadata=meta)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    names = [x['name'] for x in rows]
    vals = [x['r']['carbon_kt'] for x in rows]
    lo = [x['r']['carbon_kt'] - x['q'].loc['carbon_kt', 'p5'] for x in rows]
    hi = [x['q'].loc['carbon_kt', 'p95'] - x['r']['carbon_kt'] for x in rows]
    ax.bar(names, vals, color=[x['colour'] for x in rows], yerr=[lo, hi], capsize=4, ecolor='#6E6E6E')
    for k, ls, lab in (('B_AR_kt', '-', 'Budget, acquired rights'), ('B_AtP_kt', '--', 'Budget, ability to pay')):
        ax.axhline(b[k], color='#1A1A1A', ls=ls, lw=1.2, label=lab)
    ax.set_ylabel('Embodied carbon 2026–2050 (kt CO2e)')
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: num(v)))
    ax.legend(frameon=False)
    ax.grid(axis='y', color='#E0E0E0', lw=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'fig_total.svg'), metadata=meta)
    plt.close(fig)
    print(f'build_fallback: wrote _numbers.md, fig_annual.svg and fig_total.svg to {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
