"""RunConfig: every option a Miletus run accepts, validated, with plain-language help.

With every field at its default a run reproduces the paper's Reference (and, with a preset, the paper's
published run of that name) exactly. Ranges are checked here, so the model core never sees an invalid value;
an invalid value is refused with a message that says what is allowed.

Miletus options that are not in the paper: replacement CONST (constant net replacement rate, D15).
"""
from __future__ import annotations

import math

from decimal import Decimal
from typing import Dict, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LEVERS = ('L1', 'L2', 'L3', 'L4', 'L5', 'L6', 'L7', 'L8', 'L9', 'L10')
LEVEL_NAMES = ('reference', 'moderate', 'ambitious', 'tl')
TYPOLOGIES = ('Detached', 'Townhouses', 'Apartments')
STAGES = ('A1-A3', 'A4-A5', 'B2,B4')
NAMED_RAMPS = ('by2030', 'by2035', 'by2045')
RAMP_END_MIN, RAMP_END_MAX = 2028, 2050
# overbuild absorption (D23): the model's logistic rule absorbs the 2026 surplus by 2035; the paper's sensitivity
# evaluated by 2030, by 2045 and never (Sensitivity.py, '2026 overbuild' rows); other end years are Miletus options
NAMED_ABSORPTION = ('by2030', 'by2035', 'by2045', 'never')
ABSORPTION_END_MIN, ABSORPTION_END_MAX = 2028, 2045
# allowed ranges (Step 1 proposal, see the Step 1 report: decisions needed)
COMPLETION_RATE_MIN, COMPLETION_RATE_MAX = 0.85, 1.0
COMPLETION_LAG_MIN, COMPLETION_LAG_MAX = 0, 24
MULTIPLIER_MIN, MULTIPLIER_MAX = 0.25, 3.0
CONST_RATE_MIN_PCT, CONST_RATE_MAX_PCT = 0.0, 1.0
USER_BUDGET_YEARS = (2026, 2050)
WINDOW_ENDS = (2030, 2035, 2040, 2050)
# the ready-made runs of the paper (pathways/runs.csv): single levers, strategies S1-S3, the Pathway, TL
PRESETS = ('none', 'S1', 'S2', 'S3', 'pathway')

# levers that take a custom Reference-to-TL level (D21); L2 at TL switches on the re-occupation accounting of the
# released dwellings (pathways.run), which no level below TL has, so a blend would jump at TL: L2 keeps lambda only
BLEND_LEVERS = ('L1', 'L3', 'L4', 'L5', 'L6', 'L7', 'L8', 'L9', 'L10')
NO_BLEND_REASON = {'L2': 'L2 at TL switches on the re-occupation of released dwellings, which no level below TL '
                         'has; a Reference-to-TL blend would jump at TL (D21). Use a number 0-1 (Reference to '
                         'Ambitious).'}


class TowardTL(BaseModel):
    """A custom lever level between the Reference (tl_share 0) and the Theoretical Limit (tl_share 1): the lever's
    yearly inputs are Reference + tl_share x (TL - Reference) (D21, a Miletus option)."""
    model_config = ConfigDict(extra='forbid', frozen=True)
    tl_share: float = Field(..., ge=0.0, le=1.0, description='0 = Reference, 1 = Theoretical Limit.')

    @field_validator('tl_share', mode='before')
    @classmethod
    def _number(cls, v):
        if isinstance(v, bool):
            raise ValueError('tl_share is a number 0-1, not true/false')
        return v


Level = Union[Literal['reference', 'moderate', 'ambitious', 'tl'], float, TowardTL]


class FactorMultipliers(BaseModel):
    """Multipliers on the present-day carbon factors of one typology, by life-cycle stage (1 = the paper)."""
    model_config = ConfigDict(extra='forbid', frozen=True, populate_by_name=True)
    a1_a3: float = Field(1.0, alias='A1-A3', ge=MULTIPLIER_MIN, le=MULTIPLIER_MAX,
                         description='Product stage (materials). 1.2 means 20 % more carbon per m2 than the case studies.')
    a4_a5: float = Field(1.0, alias='A4-A5', ge=MULTIPLIER_MIN, le=MULTIPLIER_MAX,
                         description='Transport to site and construction.')
    b2_b4: float = Field(1.0, alias='B2,B4', ge=MULTIPLIER_MIN, le=MULTIPLIER_MAX,
                         description='Maintenance and replacement of parts during use.')

    def is_default(self):
        return self.a1_a3 == 1.0 and self.a4_a5 == 1.0 and self.b2_b4 == 1.0


class RunConfig(BaseModel):
    """One Miletus run. All fields are optional: the defaults are the paper's Reference."""
    model_config = ConfigDict(extra='forbid', frozen=True)

    # ---- option 1: replacement -----------------------------------------------------------------
    replacement: Literal['LOW', 'REF', 'HIGH', 'VHIGH', 'CONST'] = Field(
        'REF', description='How many existing dwellings are demolished and replaced each year (net of unconsented '
                           'additions). REF: the recent rate returns to the long-run rate (half-life 10 years). '
                           'LOW: the long-run rate (1991-2023) from now. HIGH: the 2018-2023 rate stays. '
                           'VHIGH: Very high (sensitivity, not adopted): the census-interval trend continues. '
                           'CONST: a constant rate set by the user (constant_rate_pct; a Miletus option, not in the paper).')
    constant_rate_pct: Optional[Decimal] = Field(
        None, ge=CONST_RATE_MIN_PCT, le=CONST_RATE_MAX_PCT,
        description=f'Constant net replacement rate in % of the dwelling stock per year ({CONST_RATE_MIN_PCT:g}-'
                    f'{CONST_RATE_MAX_PCT:g}), used only with replacement CONST. For scale: the paper\'s Low is '
                    '0.059 %/yr and High 0.173 %/yr. Kept as the decimal entered (send it as text for full precision).')
    # ---- option 2: completion and adoption ---------------------------------------------------------
    completion_rate: float = Field(
        0.945, ge=COMPLETION_RATE_MIN, le=COMPLETION_RATE_MAX,
        description='Share of consented floor area that is actually built (paper: 0.945, tested 0.93-0.96). '
                    'Changing it also changes the AR budget (the history behind the budget is rebuilt).')
    completion_lag_months: int = Field(
        17, ge=COMPLETION_LAG_MIN, le=COMPLETION_LAG_MAX,
        description='Months from consent to completion (paper: 17, tested 0, 15, 19). Also changes the AR budget.')
    ramp: Union[Literal['by2030', 'by2035', 'by2045'], int] = Field(
        'by2035', description='When the levers reach full strength. by2035 is the paper default (RECC). A year '
                              f'{RAMP_END_MIN}-{RAMP_END_MAX} gives the same S-curve ending that year.')
    overbuild_absorption: Union[Literal['by2030', 'by2035', 'by2045', 'never'], int] = Field(
        'by2035', description='When the dwellings built in 2026 beyond demand (the overbuild surplus, fixed by the stock '
                              'data) are taken up. by2035 is the model rule (logistic, D23); by2030, by2045 and never '
                              'are the published sensitivity cases. never: the surplus stays vacant and new building is '
                              f'not reduced. A year {ABSORPTION_END_MIN}-{ABSORPTION_END_MAX} gives the same logistic '
                              'curve ending that year (a Miletus option).')
    # ---- option 3: carbon factors --------------------------------------------------------------
    factor_multipliers: Dict[Literal['Detached', 'Townhouses', 'Apartments'], FactorMultipliers] = Field(
        default_factory=dict,
        description='Scale the present-day carbon factors by typology and stage. Missing typologies stay at 1. '
                    'Changing them also changes the AR budget.')
    decarbonisation: bool = Field(
        True, description='True: material and construction carbon fall over time (Horup et al. 2025 item paths; '
                          'Resch et al. A4-A5). False: held at 2025 technology.')
    # ---- option 4: levers ----------------------------------------------------------------------
    preset: Literal['none', 'S1', 'S2', 'S3', 'pathway'] = Field(
        'none', description='A ready-made set of levers: S1 Avoid, S2 Switch, S3 Improve, or the whole Pathway. '
                            'preset_level sets their level; entries in levers override single levers.')
    preset_level: Literal['moderate', 'ambitious', 'tl'] = Field('moderate', description='Level of the preset levers.')
    levers: Dict[Literal['L1', 'L2', 'L3', 'L4', 'L5', 'L6', 'L7', 'L8', 'L9', 'L10'], Level] = Field(
        default_factory=dict,
        description="Each lever at 'reference', 'moderate', 'ambitious', 'tl', a number 0-1 between the "
                    'Reference (0) and Ambitious (1) (the paper\'s lambda), or {"tl_share": s}: s from 0 (Reference) '
                    'to 1 (Theoretical Limit), every lever but L2 (D21; a Miletus option).')
    # ---- option 5: budget ----------------------------------------------------------------------
    budget: Literal['AR', 'AtP', 'user'] = Field(
        'AR', description='Which carbon budget the level of exceedance (LoE) is shown against: AR (acquired rights: '
                          'the sector keeps its past share) or AtP (ability to pay); both are always computed. user: '
                          'a user-defined budget (user_budget_total_kt or user_budget_kt; a Miletus option, exploratory).')
    user_budget_total_kt: Optional[float] = Field(
        None, gt=0, allow_inf_nan=False,
        description='User-defined budget, one total for 2026-2050 in kt CO2e (with budget user). The annual chart '
                    'shows it spread evenly over the 25 years; a shorter reporting window takes its share of years.')
    user_budget_kt: Optional[Dict[int, float]] = Field(
        None, description=f'User-defined budget by year, kt CO2e for every year {USER_BUDGET_YEARS[0]}-'
                          f'{USER_BUDGET_YEARS[1]} (with budget user; from an uploaded file).')
    # ---- option 6: reporting window ------------------------------------------------------------
    window_end: Literal[2030, 2035, 2040, 2050] = Field(
        2050, description='Last year of the reporting window 2026 to window_end: the carbon and the budgets are '
                          'summed over it and the verdict, cards and LoE use it. The model always runs to 2050; '
                          'committed emissions after 2050 are shown only for the 2050 window.')

    @field_validator('ramp', mode='before')
    @classmethod
    def _ramp(cls, v):
        if isinstance(v, bool):
            raise ValueError('ramp must be by2030, by2035, by2045 or a year')
        if isinstance(v, int) and not RAMP_END_MIN <= v <= RAMP_END_MAX:
            raise ValueError(f'ramp end year must be between {RAMP_END_MIN} and {RAMP_END_MAX}, got {v}')
        return v

    @field_validator('overbuild_absorption', mode='before')
    @classmethod
    def _absorption(cls, v):
        if isinstance(v, bool):
            raise ValueError('overbuild_absorption must be by2030, by2035, by2045, never or a year')
        if isinstance(v, int) and not ABSORPTION_END_MIN <= v <= ABSORPTION_END_MAX:
            raise ValueError(f'overbuild absorption end year must be between {ABSORPTION_END_MIN} and '
                             f'{ABSORPTION_END_MAX}, got {v}')
        return v

    @field_validator('levers', mode='before')
    @classmethod
    def _no_booleans(cls, v):
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(x, bool):
                    raise ValueError(f'{k}: a level is a name or a number 0-1, not true/false')
            # the core's own D21 level (levers.Blend, as lever_levels() returns it) is the same setting as tl_share
            v = {k: ({'tl_share': x.s} if type(x).__name__ == 'Blend' and hasattr(x, 's') else x) for k, x in v.items()}
        return v

    @field_validator('levers')
    @classmethod
    def _levels(cls, v):
        for k, x in v.items():
            if isinstance(x, TowardTL) and k not in BLEND_LEVERS:
                raise ValueError(f'{k}: no Reference-to-TL level. {NO_BLEND_REASON.get(k, "")}')
            if isinstance(x, (int, float)) and not 0.0 <= float(x) <= 1.0:
                raise ValueError(f'{k}: a number level must be between 0 (Reference) and 1 (Ambitious), got {x}')
        return v

    @model_validator(mode='after')
    def _constant_rate(self):
        if self.replacement == 'CONST' and self.constant_rate_pct is None:
            raise ValueError('replacement CONST needs constant_rate_pct (% per year)')
        if self.replacement != 'CONST' and self.constant_rate_pct is not None:
            raise ValueError('constant_rate_pct is set but replacement is not CONST')
        return self

    @field_validator('user_budget_kt', mode='before')
    @classmethod
    def _annual_budget(cls, v):
        if v is None:
            return v
        if not isinstance(v, dict):
            raise ValueError('user_budget_kt must be {year: kt}')
        out = {}
        for k, x in v.items():
            try:
                y = int(k)
            except (TypeError, ValueError):
                raise ValueError(f'user_budget_kt: "{k}" is not a year')
            if str(k).strip() != str(y):
                raise ValueError(f'user_budget_kt: "{k}" is not a year')
            if isinstance(x, bool) or not isinstance(x, (int, float)):
                raise ValueError(f'user_budget_kt {y}: "{x}" is not a number')
            out[y] = float(x)
        return out

    @field_validator('user_budget_kt')
    @classmethod
    def _annual_budget_values(cls, v):
        if v is None:
            return v
        want = list(range(USER_BUDGET_YEARS[0], USER_BUDGET_YEARS[1] + 1))
        missing = [y for y in want if y not in v]
        extra = sorted(y for y in v if y not in want)
        if missing:
            raise ValueError(f'user_budget_kt: years missing: {", ".join(map(str, missing))}')
        if extra:
            raise ValueError(f'user_budget_kt: years outside {want[0]}-{want[-1]}: {", ".join(map(str, extra))}')
        bad = [y for y in want if not (v[y] >= 0.0 and v[y] < float('inf'))]
        if bad:
            raise ValueError(f'user_budget_kt: values must be numbers >= 0 (year {", ".join(map(str, bad))})')
        if sum(v[y] for y in want) <= 0.0:
            raise ValueError('user_budget_kt: the budget is zero in every year')
        if not math.isfinite(math.fsum(v.values())):
            raise ValueError('user_budget_kt: the total is too large to compute')
        return {y: v[y] for y in want}

    @model_validator(mode='after')
    def _user_budget(self):
        given = [k for k in ('user_budget_total_kt', 'user_budget_kt') if getattr(self, k) is not None]
        if self.budget == 'user' and len(given) != 1:
            raise ValueError('budget user needs exactly one of user_budget_total_kt (a total) or user_budget_kt '
                             '(by year)')
        if self.budget != 'user' and given:
            raise ValueError(f'{given[0]} is set but budget is not user')
        return self

    @model_validator(mode='after')
    def _preset_level(self):
        if self.preset == 'none' and 'preset_level' in self.model_fields_set:
            raise ValueError('preset_level is set but preset is none')
        return self

    # ---- derived -------------------------------------------------------------------------------
    def lever_levels(self):
        """{lever: level} as the paper's pathways.run takes it ('reference' entries dropped; numbers as float)."""
        import miletus.core  # noqa: F401
        import levers as LV
        out = dict(LV.pathway_levers(self.preset, self.preset_level)) if self.preset != 'none' else {}
        for k, x in self.levers.items():
            if isinstance(x, TowardTL):               # D21: the ends are the paper's own levels
                out[k] = ('reference' if x.tl_share == 0.0 else 'tl' if x.tl_share == 1.0
                          else LV.Blend(x.tl_share))
            else:
                out[k] = x if isinstance(x, str) else float(x)
        return {k: out[k] for k in LEVERS if k in out and out[k] != 'reference'}

    def ramp_name(self):
        """The paper's ramp name (None for the adopted by2035), or 'byYYYY' for a custom end year."""
        r = self.ramp if isinstance(self.ramp, str) else f'by{self.ramp}'
        return None if r == 'by2035' else r

    def absorption_end(self):
        """projection.OVERBUILD_ABSORPTION_END of the run: the end year, or None (never absorbed)."""
        a = self.overbuild_absorption
        return None if a == 'never' else (a if isinstance(a, int) else int(a[2:]))

    def absorption_is_default(self):
        return self.absorption_end() == 2035

    def absorption_name(self):
        """'by2030', 'by2045', 'never', 'byYYYY' (a Miletus end year), or None for the model rule (by 2035)."""
        e = self.absorption_end()
        return None if e == 2035 else ('never' if e is None else f'by{e}')

    def constant_rate(self):
        """The constant rate as a fraction per year: the decimal entered (in %) divided by 100 in decimal arithmetic,
        then rounded once to binary. A binary pct / 100 would round twice and cannot reach every rate exactly.
        None unless replacement is CONST."""
        if self.constant_rate_pct is None:
            return None
        return float(self.constant_rate_pct / Decimal(100))

    def multipliers_are_default(self):
        return all(m.is_default() for m in self.factor_multipliers.values())

    def ar_recompute_reasons(self):
        """The settings that change the AR budget by the paper's shared-parameter rule (boundaries.AR_BASE_RULE)."""
        d = RunConfig()
        r = []
        if self.completion_rate != d.completion_rate:
            r.append('completion rate')
        if self.completion_lag_months != d.completion_lag_months:
            r.append('completion lag')
        if not self.multipliers_are_default():
            r.append('carbon-factor level')
        return r
