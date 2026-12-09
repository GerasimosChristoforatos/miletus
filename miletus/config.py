"""RunConfig: every option a Miletus run accepts, validated, with plain-language help.

With every field at its default a run reproduces the paper's Reference (and, with a preset, the paper's
published run of that name) exactly. Ranges are checked here, so the model core never sees an invalid value;
an invalid value is refused with a message that says what is allowed.

Not implemented yet (by design, Step 1): a constant net replacement rate (beta option 1, new rate).
Not available yet (decision S1-1 pending): decarbonisation off. The field exists and is validated; False is refused.
"""
from __future__ import annotations

from typing import Dict, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LEVERS = ('L1', 'L2', 'L3', 'L4', 'L5', 'L6', 'L7', 'L8', 'L9', 'L10')
LEVEL_NAMES = ('reference', 'moderate', 'ambitious', 'tl')
TYPOLOGIES = ('Detached', 'Townhouses', 'Apartments')
STAGES = ('A1-A3', 'A4-A5', 'B2,B4')
NAMED_RAMPS = ('by2030', 'by2035', 'by2045')
RAMP_END_MIN, RAMP_END_MAX = 2028, 2050
# allowed ranges (Step 1 proposal, see the Step 1 report: decisions needed)
COMPLETION_RATE_MIN, COMPLETION_RATE_MAX = 0.85, 1.0
COMPLETION_LAG_MIN, COMPLETION_LAG_MAX = 0, 24
MULTIPLIER_MIN, MULTIPLIER_MAX = 0.25, 3.0
# the ready-made runs of the paper (pathways/runs.csv): single levers, strategies S1-S3, the Pathway, TL
PRESETS = ('none', 'S1', 'S2', 'S3', 'pathway')

Level = Union[Literal['reference', 'moderate', 'ambitious', 'tl'], float]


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
    replacement: Literal['LOW', 'REF', 'HIGH'] = Field(
        'REF', description='How many existing dwellings are demolished and replaced each year. REF: the recent rate '
                           'returns to the long-run rate (half-life 10 years). LOW: the long-run rate from now. '
                           'HIGH: the 2018-2023 rate stays.')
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
        description="Each lever at 'reference', 'moderate', 'ambitious', 'tl', or a number 0-1 between the "
                    'Reference (0) and Ambitious (1), the paper\'s lambda.')
    # ---- option 5: budget ----------------------------------------------------------------------
    budget: Literal['AR', 'AtP'] = Field(
        'AR', description='Which carbon budget the level of exceedance (LoE) is shown against: AR (acquired rights: '
                          'the sector keeps its past share) or AtP (ability to pay). Both are always computed.')

    @field_validator('ramp', mode='before')
    @classmethod
    def _ramp(cls, v):
        if isinstance(v, bool):
            raise ValueError('ramp must be by2030, by2035, by2045 or a year')
        if isinstance(v, int) and not RAMP_END_MIN <= v <= RAMP_END_MAX:
            raise ValueError(f'ramp end year must be between {RAMP_END_MIN} and {RAMP_END_MAX}, got {v}')
        return v

    @field_validator('levers', mode='before')
    @classmethod
    def _no_booleans(cls, v):
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(x, bool):
                    raise ValueError(f'{k}: a level is a name or a number 0-1, not true/false')
        return v

    @field_validator('levers')
    @classmethod
    def _levels(cls, v):
        for k, x in v.items():
            if isinstance(x, (int, float)) and not 0.0 <= float(x) <= 1.0:
                raise ValueError(f'{k}: a number level must be between 0 (Reference) and 1 (Ambitious), got {x}')
        return v

    @field_validator('decarbonisation')
    @classmethod
    def _decarb(cls, v):
        if not v:
            raise ValueError(
                'decarbonisation off is not available yet: the paper\'s lever and reporting code assumes the adopted '
                'A4-A5 path (levers.a45_reference; it stops on any other path), so a frozen-technology run needs a '
                'method decision first (Step 1 report, decision S1-1)')
        return v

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
            out[k] = x if isinstance(x, str) else float(x)
        return {k: out[k] for k in LEVERS if k in out and out[k] != 'reference'}

    def ramp_name(self):
        """The paper's ramp name (None for the adopted by2035), or 'byYYYY' for a custom end year."""
        r = self.ramp if isinstance(self.ramp, str) else f'by{self.ramp}'
        return None if r == 'by2035' else r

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
