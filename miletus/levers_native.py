"""Lever levels in native units (decision R1, 2026-12-09).

λ stays the internal value of a lever (the paper's lambda: 0 = Reference, 1 = Ambitious, Moderate = 0.5; 'tl' the
Theoretical Limit); a custom level may also be a Reference-to-TL share s (levers.Blend, D21). This module only translates, using the lever parameters held for every run (D4) and the paper's
own rule (levers.native: native = Reference + λ (Ambitious - Reference), linear in λ):

* the four one-number levers, both ways: native_value(lever, λ | Blend) and lam_from_native(lever, value), and for
  the three that take a blend (L3, L6, L7) s_from_native(lever, value);
* every lever, one way, for display: native_display(lever, level), the native values a level produces
  (by typology and / or by year).

Native values are fractions (0.04 = 4 %); `display_scale` and `unit` say how to show them.
"""
from __future__ import annotations

import numpy as np

import miletus.core  # noqa: F401
import levers as LV

ONE_NUMBER = {
    'L2': dict(parameter='vacancy rate of the dwelling stock', unit='% of dwellings', display_scale=100.0),
    'L3': dict(parameter='reduction of demolition and of the recent replacement surge', unit='% reduction',
               display_scale=100.0),
    'L6': dict(parameter='share of new floor area built on previously developed land', unit='% of new floor area',
               display_scale=100.0),
    'L7': dict(parameter='reduction of soil carbon loss per m2', unit='% reduction', display_scale=100.0),
}
OTHER = ('L1', 'L4', 'L5', 'L8', 'L9', 'L10')


def _params():
    from miletus.run import _params as p
    return p()


def _years():
    from miletus.run import RunConfig, _context, _key, projection_settings
    return np.asarray(_context(_key(projection_settings(RunConfig())), 'REF')['years'])


def _ends(lever):
    """(Reference, Ambitious, TL) native values of a one-number lever (held parameters)."""
    p = _params()[lever]
    if lever == 'L2':
        return float(p['v']['reference']), float(p['v']['ambitious']), float(p['tl'])
    if lever == 'L3':
        tl = p['tl']
        if tl['d_demolition'] != tl['d_surge']:
            raise RuntimeError('L3: TL reduces demolition and surge by different shares; not one number.')
        return float(p['d']['reference']), float(p['d']['ambitious']), float(tl['d_demolition'])
    if lever == 'L6':
        return float(p['s']['reference']), float(p['s']['ambitious']), float(p['tl'])
    if lever == 'L7':
        soil, tl = p['soil_factor_2025'], p['tl']
        x_tl = {t: 1.0 - float(tl[t]) / float(soil[t]) for t in soil}
        v = list(x_tl.values())
        if max(v) - min(v) > 1e-12:
            raise RuntimeError('L7: TL is not one reduction share for every typology.')
        return float(p['x']['reference']), float(p['x']['ambitious']), v[0]
    raise ValueError(f'{lever} is not a one-number lever; one-number levers: {sorted(ONE_NUMBER)}')


def native_value(lever, level):
    """The native value (fraction) of a one-number lever at a level ('reference' | 'moderate' | 'ambitious' | 'tl' |
    λ in [0, 1]), as levers.native computes it."""
    ref, amb, tl = _ends(lever)
    lam = LV.lam_of(level)
    if lam == 'tl':
        return tl
    if isinstance(lam, LV.Blend):                     # D21: Reference + s (TL - Reference), as levers.native mixes
        if lever == 'L3':
            return float(LV.native(_params(), 'L3', lam, _years())['d_demolition'])
        if lever == 'L7':
            return float((1.0 - lam.s) * 0.0 + lam.s * tl)
        return float(LV.native(_params(), lever, lam, _years()))
    if lever == 'L3':
        return float(LV.native(_params(), 'L3', lam, _years())['d_demolition'])
    if lever == 'L7':
        return float(lam * _params()['L7']['x']['ambitious'])       # levers.native: soil x (1 - λ x_Ambitious)
    return float(LV.native(_params(), lever, lam, _years()))


def lam_from_native(lever, value, tol=0.0):
    """λ of a native value (fraction) of a one-number lever. Allowed: from the Reference to the Ambitious value; the
    Theoretical Limit is the level 'tl', not a λ. A value within `tol` of an end is that end exactly (an entry typed to
    the displayed precision, e.g. 5.39 % for the Reference 5.38745 %). Refused otherwise, with the allowed range in the
    message; never replaced by another value."""
    ref, amb, tl = _ends(lever)
    value = float(value)
    tol = max(float(tol), 1e-15)
    if abs(value - ref) <= tol:
        return 0.0
    if abs(value - amb) <= tol:
        return 1.0
    lo, hi = min(ref, amb), max(ref, amb)
    if not lo <= value <= hi:
        sc, u = ONE_NUMBER[lever]['display_scale'], ONE_NUMBER[lever]['unit']
        raise ValueError(out_of_range(lever, value, ref, amb, 'Ambitious')
                         + f' The Theoretical Limit ({tl * sc:.2f} {u}) is a level of its own.')
    return float(min(1.0, max(0.0, (value - ref) / (amb - ref))))


def s_from_native(lever, value, tol=0.0):
    """D21: the Reference-to-TL share s of a native value (fraction) of a one-number lever that takes a blend (L3, L6,
    L7). Allowed: from the Reference to the Theoretical Limit; a value within `tol` of an end is that end exactly.
    Refused otherwise, with the allowed range; never replaced by another value."""
    from miletus.config import BLEND_LEVERS, NO_BLEND_REASON
    if lever not in BLEND_LEVERS:
        raise ValueError(NO_BLEND_REASON.get(lever, f'{lever} takes no Reference-to-TL level.'))
    ref, amb, tl = _ends(lever)
    value = float(value)
    tol = max(float(tol), 1e-15)
    if abs(value - ref) <= tol:
        return 0.0
    if abs(value - tl) <= tol:
        return 1.0
    lo, hi = min(ref, tl), max(ref, tl)
    if not lo <= value <= hi:
        raise ValueError(out_of_range(lever, value, ref, tl, 'Theoretical Limit'))
    return float(min(1.0, max(0.0, (value - ref) / (tl - ref))))


def out_of_range(lever, value, ref, end, end_name):
    """The refusal message of a native entry: the value, the allowed range and its ends, in display units."""
    s, u = ONE_NUMBER[lever]['display_scale'], ONE_NUMBER[lever]['unit']
    lo, hi = sorted((ref * s, end * s))
    return (f'{lever}: {value * s:g} {u} is outside the allowed range {lo:.2f} to {hi:.2f} {u} '
            f'(Reference {ref * s:.2f}, {end_name} {end * s:.2f}).')


def one_number_table():
    """For display: each one-number lever's parameter, unit and its Reference / Moderate / Ambitious / TL values."""
    return {L: dict(ONE_NUMBER[L], **{lv: native_value(L, lv) for lv in ('reference', 'moderate', 'ambitious', 'tl')})
            for L in ONE_NUMBER}


def native_display(lever, level):
    """For display: the native values a level produces, as levers.native returns them for the run years
    (by typology and / or by year), with the paper's parameter description (levers.LEVER_PARAMETER)."""
    years = _years()
    v = LV.native(_params(), lever, level, years)

    def plain(x):
        if isinstance(x, dict):
            return {k: plain(y) for k, y in x.items()}
        a = np.asarray(x, float)
        if a.ndim == 1 and len(a) == len(years):
            return {int(y): float(z) for y, z in zip(years, a)}
        return float(a) if a.ndim == 0 else a.tolist()
    return dict(lever=lever, level=level, parameter=LV.LEVER_PARAMETER.get(lever, ''), values=plain(v))
