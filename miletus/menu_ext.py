"""The extended Monte Carlo menu (D36): exact bands, with the paper's method and its 5,000 draws, for
  * every pair of levers at moderate, ambitious or tl, the others at Reference;
  * every combination of two or more levers within one strategy group (Avoid L1-L5, Switch L6-L8, Improve L9-L10) at
    named levels, the others at Reference;
  * each single lever at a custom value 0.25, 0.5 or 0.75 (the Reference-to-TL share; L2 on its lambda scale,
    Reference to Ambitious), the others at Reference;
all with the levers at full strength by 2035, and without the runs the first menu (D20) already has.

Computed offline (scripts/build_mc_menu.py --part ext-mc / ext-shapley, .github/workflows/mc-menu-extended.yml) and
stored compactly: an index (menu_ext/index.csv) and one gzip CSV per group and kind, each loaded the first time a run
of that group asks for it. A run is found by its settings code (code(): lever levels and ramp only), so a custom value
gets its band only if it matches exactly.
"""
from __future__ import annotations

import functools
import itertools
import os

import pandas as pd

import miletus.core  # noqa: F401
import levers as LV
from miletus.config import BLEND_LEVERS, LEVERS, RunConfig, TowardTL

DIR = 'pathways/menu_ext'                      # under the pack's precomputed data (layout.data)
GROUPS = ('pairs', 'avoid', 'switch', 'custom', 'requested')
BASE_GROUPS = GROUPS[:4]
REQUESTED = 'requested.txt'       # settings codes added from usage counts (scripts/missing_bands.py); may be absent
KINDS = ('summary', 'annual', 'shapley')
LEVELS = ('moderate', 'ambitious', 'tl')
LETTER = {'moderate': 'm', 'ambitious': 'a', 'tl': 't'}
CUSTOM_VALUES = (0.25, 0.5, 0.75)
STRATEGY_GROUP = {'avoid': LV.STRATEGIES['S1'], 'switch': LV.STRATEGIES['S2'], 'improve': LV.STRATEGIES['S3']}


def code(cfg: RunConfig) -> str:
    """The settings code of a run: its ramp and its active levers, nothing else (e.g. 'by2035.L1m.L3t',
    'by2035.L4s0.25', 'by2035.L2x0.5'). m, a, t: moderate, ambitious, tl; s: a Reference-to-TL share; x: the paper's
    lambda (Reference to Ambitious); numbers as Python writes the exact value. Used as the key of the extended menu
    and as the anonymous run_combo count (D36)."""
    ramp = cfg.ramp if isinstance(cfg.ramp, str) else f'by{cfg.ramp}'
    parts = [ramp]
    for L, x in cfg.lever_levels().items():
        if isinstance(x, str):
            parts.append(L + LETTER[x])
        elif isinstance(x, LV.Blend):
            parts.append(f'{L}s{x.s!r}')
        else:
            parts.append(f'{L}x{float(x)!r}')
    return '.'.join(parts)


def parse(text: str) -> RunConfig:
    """The RunConfig of a settings code (the inverse of code(); every other option at its default). ValueError if the
    code is not one code() writes."""
    parts = text.strip().split('.')
    ramp, levers = parts[0], {}
    if not ramp.startswith('by'):
        raise ValueError(f'not a settings code: {text!r}')
    ramp = ramp if ramp in ('by2030', 'by2035', 'by2045') else int(ramp[2:])
    rest, i = parts[1:], 0
    while i < len(rest):                      # a number has its own '.': L3s0.25 is 'L3s0' + '25'
        tok = rest[i]
        L = 'L10' if tok.startswith('L10') else tok[:2]
        kind = tok[len(L):]
        if kind in ('m', 'a', 't'):
            levers[L] = {v: k for k, v in LETTER.items()}[kind]
        elif kind[:1] in ('s', 'x'):
            num = kind[1:] + ('.' + rest[i + 1] if i + 1 < len(rest) and rest[i + 1][:1].isdigit() else '')
            i += num.count('.') if '.' in num else 0
            levers[L] = TowardTL(tl_share=float(num)) if kind[0] == 's' else float(num)
        else:
            raise ValueError(f'not a settings code: {text!r}')
        i += 1
    cfg = RunConfig(levers=levers, ramp=ramp)
    if code(cfg) != text.strip():
        raise ValueError(f'not a settings code as code() writes it: {text!r}')
    return cfg


def _base_codes():
    """Codes of the first menu (D20) and the paper's runs: not computed again."""
    out = {code(RunConfig()), code(RunConfig(preset='pathway', preset_level='moderate')),
           code(RunConfig(preset='pathway', preset_level='ambitious')), code(RunConfig(preset='pathway', preset_level='tl'))}
    for ramp in ('by2030', 'by2035', 'by2045'):
        for lv in LEVELS:
            for L in LEVERS:
                out.add(code(RunConfig(levers={L: lv}, ramp=ramp)))
            for S in LV.STRATEGIES:
                out.add(code(RunConfig(preset=S, preset_level=lv, ramp=ramp)))
            out.add(code(RunConfig(preset='pathway', preset_level=lv, ramp=ramp)))
    return out


@functools.lru_cache(maxsize=1)
def runs():
    """[(code, group, RunConfig)] of the extended menu, in a fixed order, without duplicates or first-menu runs."""
    base, seen, out = _base_codes(), set(), []

    def add(group, levers):
        c = RunConfig(levers=levers)                # by 2035, the adopted ramp
        k = code(c)
        if k in base or k in seen:
            return
        seen.add(k)
        out.append((k, group, c))

    for a, b in itertools.combinations(LEVERS, 2):
        for la, lb in itertools.product(LEVELS, repeat=2):
            add('pairs', {a: la, b: lb})
    for group in ('avoid', 'switch', 'improve'):
        ls = STRATEGY_GROUP[group]
        for k in range(3, len(ls) + 1):                 # pairs are in 'pairs'
            for sub in itertools.combinations(ls, k):
                for lv in itertools.product(LEVELS, repeat=k):
                    add(group, dict(zip(sub, lv)))
    for L in LEVERS:
        for s in CUSTOM_VALUES:
            add('custom', {L: TowardTL(tl_share=s) if L in BLEND_LEVERS else s})
    for k in requested_codes():                     # from usage counts; computed in a run of their own
        c = parse(k)
        if k not in base and k not in seen:
            seen.add(k)
            out.append((k, 'requested', c))
    return tuple(out)


def requested_codes():
    """The codes in menu_ext/requested.txt (one per line, '#' comments), in file order; () if there is none."""
    p = _path(REQUESTED)
    if not os.path.exists(p):
        return ()
    with open(p, encoding='utf-8') as f:
        return tuple(x.strip() for x in f if x.strip() and not x.startswith('#'))


# ---------------------------------------------------------------- lookup (app) ----
def _path(name):
    import layout
    return layout.data(f'{DIR}/{name}')


@functools.lru_cache(maxsize=1)
def index():
    """{code: group} of the extended menu, or {} before it is built."""
    p = _path('index.csv')
    if not os.path.exists(p):
        return {}
    d = pd.read_csv(p, usecols=['code', 'group'], dtype=str)
    return dict(zip(d['code'], d['group']))


@functools.lru_cache(maxsize=None)
def _part(group, kind):
    """One stored part, loaded on first use: rows by code (a dict of DataFrames, so a lookup is cheap)."""
    d = pd.read_csv(_path(f'{kind}_{group}.csv.gz'), float_precision='round_trip')
    return {k: g.drop(columns='run').reset_index(drop=True) for k, g in d.groupby('run', sort=False)}


def default_options(cfg: RunConfig):
    """Every option the draws or the band set-up depend on is at its default (as run.menu_band)."""
    d = RunConfig()
    return (cfg.replacement == d.replacement and cfg.completion_rate == d.completion_rate
            and cfg.completion_lag_months == d.completion_lag_months and cfg.multipliers_are_default()
            and cfg.decarbonisation and cfg.absorption_is_default())


def band(cfg: RunConfig):
    """(summary band, annual band) of the extended menu, or (None, None)."""
    if not default_options(cfg):
        return None, None
    k = code(cfg)
    g = index().get(k)
    if g is None:
        return None, None
    s = _part(g, 'summary')[k]
    cols = ['mean', 'p5', 'p25', 'p50', 'p75', 'p95', 'probability_LoE_at_most_1']
    summ = {r['quantity']: {c: (None if pd.isna(r[c]) else float(r[c])) for c in cols} for _, r in s.iterrows()}
    return summ, _part(g, 'annual')[k].copy()


def shapley(cfg: RunConfig):
    """The exact Shapley split of a multi-lever run of the extended menu (columns as contributions.shapley), or None."""
    if not default_options(cfg):
        return None
    k = code(cfg)
    g = index().get(k)
    if g is None or g == 'custom':
        return None
    df = _part(g, 'shapley').get(k)
    return None if df is None else df.copy()
