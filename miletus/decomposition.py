"""Sufficiency/efficiency split of the change in embodied carbon between the Reference and a run (D45).

The window's embodied carbon is C = A x I, with A the new floor area built in the reporting window (Mm2) and
I = C / A its carbon per m2 (kt / Mm2 = kg CO2e per m2), the totals of the "Floor area and carbon intensity" scatter.
The change C_run - C_ref is split by the additive LMDI-I decomposition (Ang 2004, Energy Policy 32(9), 1131-1139):

    L    = (C_run - C_ref) / (ln C_run - ln C_ref)      (L = C_ref when C_run = C_ref)
    dC_A = L ln(A_run / A_ref)                          less (or more) floor area: sufficiency
    dC_I = L ln(I_run / I_ref)                          less (or more) carbon per m2: efficiency

Because ln(C_run / C_ref) = ln(A_run / A_ref) + ln(I_run / I_ref), dC_A + dC_I = C_run - C_ref exactly, with no
residual. Only window totals the app already shows are used; no model code is called here.
"""
from __future__ import annotations

import math


def log_mean(a: float, b: float) -> float:
    """The logarithmic mean L(a, b) = (a - b) / (ln a - ln b), L(a, a) = a; a, b > 0."""
    if a <= 0 or b <= 0:
        raise ValueError('the logarithmic mean needs two positive values')
    if a == b:
        return a
    return (a - b) / (math.log(a) - math.log(b))


def lmdi(area_ref: float, carbon_ref: float, area_run: float, carbon_run: float) -> dict:
    """{'total', 'area', 'intensity', 'share_area', 'share_intensity'}: the change in carbon (kt CO2e, run minus
    Reference) and its two LMDI-I effects. A negative effect is a reduction. The shares are each effect over the total
    change (None when the total change is zero)."""
    if min(area_ref, carbon_ref, area_run, carbon_run) <= 0:
        raise ValueError('floor area and carbon must be positive')
    i_ref, i_run = carbon_ref / area_ref, carbon_run / area_run
    L = log_mean(carbon_run, carbon_ref)
    d_area = L * math.log(area_run / area_ref)
    d_int = L * math.log(i_run / i_ref)
    total = carbon_run - carbon_ref
    share = (lambda d: None if total == 0 else d / total)
    return dict(total=total, area=d_area, intensity=d_int, share_area=share(d_area), share_intensity=share(d_int))


def lmdi_views(ref_view: dict, run_view: dict) -> dict:
    """lmdi() of two window views (miletus.window.view) over the same reporting window."""
    if ref_view['end'] != run_view['end']:
        raise ValueError('the Reference and the run must cover the same reporting window')
    return lmdi(ref_view['floor_area_Mm2'], ref_view['carbon_kt'], run_view['floor_area_Mm2'], run_view['carbon_kt'])
