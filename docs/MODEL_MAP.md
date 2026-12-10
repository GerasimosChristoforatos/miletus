# Miletus model map (Step 0)

What this document is: a read-only map of the paper model, written before any Miletus code exists. It says where every
beta option enters the paper code, what has to move into the New Zealand country pack, how the new constant
replacement option could be added, and which outputs a single run already produces. Nothing in the paper repository
was changed.

Written 2026-12-09.

## 0. Source version and how it was checked

| item | value |
|---|---|
| repository | `GerasimosChristoforatos/housing-carbon-pathways-nz` (public) |
| version mapped | branch `release/model-v5.0.0`, commit `f8d21fb7b47f6e764067f0774b7be8b3b3a786ca` (2026-11-26), `runprofile.MODEL_VERSION = '5.0.0'` |
| latest tag | `v4.10.2` = commit `1059d6103bb075fc5bc0bb2b9f98338a6fb7df98`. The v5.0.0 CHANGELOG calls it "the release candidate for model-v5.0.0" |
| `main` | `a8add58` (merge of v4.10.2). v5.0.0 is 17 commits ahead of the tag and is **not merged and not tagged** (at the time of this map; since tagged `model_v5.0.0`, see D1) |

**Why v5.0.0 and not the tag.** The brief says v5.0.0 if it exists, else the latest tag. v5.0.0 exists, but only as a
branch. It is the version the CHANGELOG calls the final model, and its science differs from the tag: the L1 Theoretical
Limit definition and the re-occupation pool rule changed. The Reference, Moderate, Ambitious and TL results are the
same in both; L1-at-TL-alone, the TL Shapley shares and some sensitivity rows differ. This map describes v5.0.0. **You need to
confirm this** (decision D1).

**Environment for the measurements below:** Python 3.11.18 (the paper's release used 3.11.17) with the exact pins of
the paper's `requirements.txt` (numpy 2.4.6, pandas 3.0.6, scipy 1.17.1). Profile `full`, which reads the committed
`outputs/data/`. Probe scripts were kept outside both repositories.

**Reproduction check already done.** I called the paper functions directly in memory, with no files written. The
Reference, the Moderate and Ambitious Pathways and TL reproduce `outputs/data/pathways/runs.csv` **bit for bit**:
`carbon_kt`, `LoE_AR`, `LoE_AtP`, `committed_lower_kt` and `committed_upper_kt` all have 0 ulp difference.
One trap for the Miletus tests: pandas' default CSV float parser is off by 1 ulp on some values (it gave false 1-ulp
differences here). The lock comparison must read CSVs with `float_precision='round_trip'`.

## 1. The run chain

```
data/raw/ ──data/build_*.py──> data/derived/ ──Building_factors.main()──> outputs/data/factors/*.csv   (offline)
                                                                                    │
REFERENCE CONTEXT (one per projection setting)                                      ▼
  validation.run_boss(**settings)       sets projection.py module globals, then calls projection.main()   0.6 s
    projection.main()                    returns B = every local variable (dict)
      lagged_consents, pipeline_years    consents x COMPLETION_RATE, shifted COMPLETION_LAG_MONTHS
      engine.calibrate_stock             historical stock identity
      engine.census_interval_rates       net replacement from census dwelling counts
      engine.identity_residuals,         F1 starting surplus
        engine.starting_surplus
      engine.replacement_path            forward net replacement (REPLACEMENT_VARIANT)  <- option 1
      load_decarb, load_decarb_a45       A1-A3 / A4-A5 paths (DECARB_MODE, DECARB_A45)    <- option 3
      events.row_factors, events.kernel  time-resolved B2/B4
      engine.forward -> engine.market_excess (2026-27 overbuild, absorbed by 2035) -> engine.forward
  boundaries.py (offline script)        -> outputs/data/aesa/annual.csv: B_AR, B_AtP by year (2026-2050)
  pathways.boundaries()                 reads that file
  pathways.resolve_params(B)            -> levers.resolve: Reference/Moderate/Ambitious/TL value of every lever   2.3 s
                                           (runs a 2nd projection.main with HH_PROPENSITY='B' for L1;
                                            Harrell-Davis bootstrap for L5/L8 intervals)
  pathways.base_context(B, scen, bounds) -> ctx                                                              0.3 s
                                                    │
ONE RUN (pure function of ctx, params, lever levels, ramp)                          ▼
  pathways.run(ctx, params, levels, ramp_name)                                                               ~2 ms
    levers.inputs                        levels -> modified engine inputs (fi) and households
    engine.forward (join = 0)            requirement without overbuild
    engine.absorb_overbuild              Reference overbuild, held fixed in every run
    carry_negative, reoccupation / use_in_year   release accounting (L1/L2 at TL)
    engine.forward (join = ...)          the run: E (floor area, carbon by year and typology)
  pathways.metrics(ctx, R)               cumulative carbon, stages, committed (events.committed,
                                         events.c14_committed), LoE (aesa.cumulative_loe)       run + metrics: 15-23 ms
  pathways.annual_rows, band_rows        annual table; demand bands (bands.py)
  pathways.compute()                     the paper's batch: named runs, Shapley, waterfalls, back-cast (not needed per user run)
```

Measured (median of 20, after setup): `run` 1.9–2.5 ms; `run` + `metrics` (with committed and LoE) 14.5 ms Reference,
15.5 ms Moderate, 16.2 ms Ambitious, 22.6 ms TL. Setup: import 0.2 s, `projection.main` 0.6 s, `levers.resolve` 2.3 s,
`base_context` 0.3 s. The "~3 s setup" in the brief is mostly `levers.resolve`.

**Two facts that shape Miletus:**
1. **Two layers of options.** Options 1, 2 (rate, lag) and 3 (decarbonisation, factors) change the **Reference
   context**, which `projection.main` builds (0.6 s, plus 2.3 s if the lever values are re-resolved). Options 2 (ramp),
   4 and 5 act only in the **run** (about 2 ms). So `run(config)` should cache contexts by their context settings and
   build a new one only when those change.
2. **Settings are module globals.** `projection.py` has 71 module-level constants; `run_boss` overrides them
   by `setattr` after `importlib.reload`. Miletus must keep this mechanism at first (so the lock holds) and feed the
   constants from the country pack. Turning them into function arguments is a refactor for later (section 7).

## 2. Beta options: where each enters

Legend. **Layer**: C = changes the Reference context (rebuild ~0.6 s); R = run level (~2 ms).
**AR budget**: what the paper's own rule (`boundaries.AR_BASE_RULE`, section 3) says happens to the acquired-rights
budget. **Anchor**: an existing paper output that Miletus must reproduce exactly when the option is set to that value.

| # | option | enters at (file: function, parameter) | today | layer | AR budget | lock risk | anchor (exact test) |
|---|---|---|---|---|---|---|---|
| 1a | Replacement Low / Reference / High (+ Very High) | `projection.py:1220` `engine.replacement_path(REPLACEMENT_VARIANT, ...)`; `pathways.SCENARIOS` | parameter (`REPLACEMENT_VARIANT` = `LOW`/`REF`/`HIGH`/`VHIGH`; `REPLACEMENT_HALF_LIFE` 10) | C | fixed (Reference budget) | low | `pathways/runs.csv` rows with scenario LOW/HIGH/VHIGH (Reference, both Pathways, TL); `sensitivity/replacement_variants.csv`; half-life 5/15 rows of `sensitivity/reference_carbon.csv` |
| 1b | Constant net replacement x %/yr | new variant in `engine.replacement_path` | **core change** (design in section 5; not in this session) | C | fixed | low if added as a new branch | x = long-run rate must equal LOW bit for bit; x = 2018–23 rate must equal HIGH |
| 2a | Completion rate (0.945) | `projection.COMPLETION_RATE`; used in the history, census rates, F1 surplus, 2025 anchor, overbuild (`projection.py:478`, `982`, `1485`, `1608`) | parameter | C | **recomputed** (F5: the rate turns 2016–25 consents into the floor area behind the AR base) | low | `sensitivity/reference_carbon.csv` rows 0.93 / 0.95 / 0.96 and their AR bases (`boundaries.one_at_a_time_bases`) |
| 2b | Completion lag (17 months) | `projection.COMPLETION_LAG_MONTHS` (`projection.py:493`, `1018`); sets the number of observed pipeline years (2026–27 at 17) | parameter (integer months ≥ 0; 0 switches to the nowcast and the census under-construction correction) | C | **recomputed** (F5) | low | rows 0 / 15 / 19 months of `sensitivity/reference_carbon.csv` |
| 2c | Lever adoption ramp (by 2030 / **2035** / 2045 / custom) | `levers.ramp_named(years, name)` via `pathways.run(..., ramp_name)`; rule `levers.adoption_window(end)` | named windows only (`by2030`, `by2035`, `by2045`, `from2027`); **custom end year = small core change** (`ramp_named` must accept a number) | R | fixed | low | `pathway-moderate/ambitious-by2030/-by2045` rows of `runs.csv` |
| 3a | Carbon factors by typology × stage (A1–A3, A4–A5, B2/B4) | `factors_material.csv` → `projection.main` (`MAT_STAGE`, `UPFRONT_2025`, `DECARB*`, `EVENTS`, `C14_SPLIT`) → `ctx` (`a13_2025`, `red13`, `a45_2025`, `red45`, `events`, `events_a13`, L10 class paths, committed profiles) | **no parameter** (factors come from files). Needs a factor transform; design in note 3a below | C | **recomputed** (present-day factor level: the "Single case study" and "jackknife" rows) | **medium** (many places must scale together) | multiplier 1 = bit-identical; typology-wide multipliers reproduce the "Single case study: lowest / highest" and "jackknife" rows of `sensitivity/reference_carbon.csv` |
| 3b | Material intensities | the model holds **carbon** per m² by 6 material groups × stage × typology (`factors_material.csv`) and item-level carbon per case (`data/derived/material_items.csv`) | **not held as material quantities** (no kg of material per m²) | – | – | – | – |
| 3c | Decarbonisation on / off | `projection.DECARB_MODE` (`horup_item` → `none`) and `DECARB_A45` (`resch` → `held`) = the paper's `Sensitivity.FROZEN_CASE` | parameter | C | fixed (future technology only) | low | "Frozen technology: 2025 factors held" row; AESA case `vi_frozen` |
| 4 | Levers L1–L10, each Reference / Moderate / Ambitious / TL / custom | `levels` dict → `levers.inputs` → `levers.native`; ready-made runs from `levers.pathway_levers` (S1–S3, Pathway) and `levers.tl_levels` | levels and any mix work today (e.g. `{'L1': 'tl', 'L3': 'ambitious'}`); **λ ∈ [0, 1]** between Reference and Ambitious works today; **a custom native value does not** (note 4) | R | fixed | low | `runs.csv` (every named run), `lambda_sweep.csv` (λ = 0.0–1.0 in 0.1 steps per lever), `shapley_subsets.csv` (all 1,024 combinations at each level) |
| 5 | Budget view AR / AtP | `pathways.metrics`: `LoE_AR`, `LoE_AtP` (both always computed) | display choice only | – | – | none | `runs.csv` |

**Note 2a/2b: lever values after a Reference change.** The paper resolves lever values **once, on the paper Reference**, and
applies them unchanged to the Low/High/Very High contexts (`pathways.compute`, `tools/sensitivity_tables.py`). Its
Monte Carlo does the same and applies the ratios to each draw's own inputs (`pathways_mc.py` docstring). Some lever
values come from the Reference itself: the L1 gap, the L2 Reference vacancy, the L4 size margin, the L6 Reference
brownfield share. Miletus can follow the paper's convention (hold the paper's resolved values) or re-resolve them per
context (+2.3 s, and a different method from the paper's). Decision D4.

**Note 2c: the ramp does not move everything.** L10 has no logistic ramp: the Horup scenario path is its timing.
L1 at TL follows the census speed limit, not the ramp. The 2026 overbuild absorption (`OVERBUILD_ABSORPTION_END = 2035`)
is a separate Reference setting. The paper's by-2030/by-2045 runs leave absorption at 2035, and Miletus should keep
that.

**Note 3a: how factor edits must propagate.** The A1–A3 decarbonisation is stored as an **absolute** reduction in kg per m²
(`load_decarb` returns `v[0] - v`). If a user lowers a 2025 factor and the reduction is not scaled with it, the path can
go negative. Edits should therefore be multipliers k (stage × typology) applied to the whole path (2025 value and
reduction). They must reach the matching event kernels (by component), the L10 class paths and kernels, and the
committed profiles. Soil is not touched. The paper's own precedent is the case-study rows, which scale a typology's
construction factors and event profile by one k (`boundaries.one_at_a_time_bases`). I recommend applying this as a
transform of the built context (no change to engine code), with k = 1 tested bit for bit.

**Note 4: what "custom value" can mean.** Every lever has a native parameter (`levers.LEVER_PARAMETER`), but its shape
differs:
- one number: L2 (vacancy v), L3 (d), L6 (share s), L7 (x);
- one number per typology: L4 (f), L5 (r);
- a path by year: L1 (household size S), L9 (A4–A5 path);
- a path by typology and year: L8 (r), L10 (m).

The paper defines in-between settings only as λ between Reference and Ambitious. The TL is structurally different for
L1 (speed limit), L9 (a different cut) and L10 (near-zero cement and steel), so "between Ambitious and TL" is not
defined. Decision D5.

## 3. The budget is not fully fixed in the paper (shared-parameter rule)

The 2 °C carrying capacity (SOS = 6.81E12 kg/yr, Bjørn & Hauschild 2015) and the AtP inputs (GDP per capita, alpha,
sector share, populations) do not depend on any beta option. The **acquired-rights** budget does, through its base
`I_sec,base`: the sector's mean annual emissions in 2016–2025, computed from the observed history with the model's own
completion rate, lag and 2025 carbon factors. The paper rules (`boundaries.AR_BASE_RULE`, `boundaries.py:124–189`;
"shared-parameter rule", Groen & Heijungs 2017) that a row which changes the **completion rate, the lag or the level of
the present-day carbon factors recomputes** the AR base. Rows that change only future technology, replacement, levers or
roll-out keep it.

So "the 2 °C budget stays fixed" holds for SOS, for AtP, and for options 1, 2c, 3c, 4 and 5. Under the paper's method
it does **not** hold for options 2a, 2b and 3a, whose AR budget must be recomputed. Keeping it fixed there would produce
LoE values different from the paper's own sensitivity rows. The recompute is cheap (`boundaries.base_with_factors` and
`historical_emissions` on the context's history). Decision D3.

## 4. What moves to the NZ country pack

**Scope warning.** Moving constants into `packs/nz/` is mechanical. The harder part is that several **methods** are
shaped by New Zealand data structures: Stats NZ monthly consents by typology with retirement villages; census
empty/away counts and the 2013–2018 definition break; Stats NZ household projections with propensities A/B; the DHE
consent-driven household estimates; the 16 NZ case studies. A Layer 2 (Eurostat) pack will need data adapters, not
only different numbers. I recommend that Step 1 moves the **values and files** (no logic change, lock byte-identical)
and that the data-shape adapters are designed with Layer 2.

### 4a. Data files (all → `packs/nz/data/`, with licence in `sources.csv`)

| file(s) | content | builder | source / terms |
|---|---|---|---|
| `data/derived/consents_monthly.csv`, `consents_revisions.csv` | monthly consents: dwellings, floor area, value by typology, RV | `build_consents.py` | Stats NZ (CC BY 4.0) |
| `data/popdata.xlsx`, `histpopdata.xlsx`, `derived/population_quarterly.csv` | population projection (5th/50th/95th), ERP history, quarterly ERP | `build_population_quarterly.py` | Stats NZ |
| `data/oldhouseholddata.xlsx`, `derived/households_proj_2023base.csv` | DHE households; 2023-base household projections (A/B × Low/Medium/High) | `build_households_2023.py` | Stats NZ |
| `data/occ-unocc-2013.xlsx`, `derived/census_dwellings.csv` | census occupancy 1981–2023 | `build_census.py` | Stats NZ |
| `derived/census_living_arrangements.csv`, `census_household_targets.csv`, `census_one_person_share.csv`, `erp_age_groups.csv` | headship by age (L1 by-age sensitivity, back-check) | `build_census_headship.py` | Stats NZ |
| `data/building_data.xlsx`, `derived/material_items.csv`, `derived/lca_events.csv`, `derived/lca_excluded_lines.csv`, `data/material_item_map.csv` | the 16 NZ case studies (Christoforatos & Pickering 2026) and the item → Horup S4 mapping | `build_material_items.py`, `build_lca_events.py` | author (CC BY 4.0) |
| `derived/horup2025_table_s4.csv`, `horup2025_table_s3_archetypes.csv` | decarbonisation paths (Danish, used as NZ assumption) | `build_horup.py` | Horup et al. 2025 (journal terms) |
| `derived/oecd_hm112_vacancy.csv` | L2 TL (Switzerland) | `build_oecd_vacancy.py` | OECD |
| `derived/nz_gdp_quarterly.csv`, `wdi_economies.csv`, `wdi_world_aggregate.csv`, `wpp2024_population_median.csv` | AtP and AR inputs | `build_gdp.py`, `build_wdi.py`, `build_wpp.py` | Stats NZ, World Bank (CC BY 4.0), UN WPP |
| `outputs/data/factors/*.csv` (14 files) | derived factors | `Building_factors.py` | derived (CC BY 4.0) |
| `data/raw/MANIFEST.csv` | URL, SHA-256 and date of every raw file | `fetch_sources.py` | – |

### 4b. Settings: `projection.py`

| constant | value | line | basis |
|---|---|---|---|
| `COMPLETION_RATE`, `COMPLETION_RATE_BAND` | 0.945; (0.93, 0.96) | 478–479 | Greenaway-McGrevy & Jones 2023 (Auckland) |
| `COMPLETION_LAG_MONTHS` | 17 | 493 | Jones et al. 2025; Stats NZ experimental indicators |
| `DEMOLITION_RATE` | 0.00135 | 497 | Page 2009, BRANZ SR214 |
| `NET_REPLACEMENT_WINDOW`, `RECENT_INTERVAL` | (1991, 2023); (2018, 2023) | 297, 321 | census years |
| `REPLACEMENT_VARIANT`, `REPLACEMENT_HALF_LIFE` | 'REF'; 10 | 319–320 | author |
| `HH_SIZE_VARIANT`, `HH_PROPENSITY`, `HH_SIZE_PAIRED`, `HH_SIZE_PATH`, `HH_SIZE_PACE_WINDOW`, `S_TAIL`, `S_ANCHOR_YEAR` | Medium; A; …; statsnz_2023; (2018, 2023); pchip_secant; 2023 | 95–134 | Stats NZ |
| `HH_REBASE_BASE`, `HH_REBASE_CENSUS` | 2018-06-30; 2023-06-30 | 169 | census dates |
| `COL_GFA`, `COL_TYPOLOGIES`, `COL_DWELLINGS_TOTAL`, `COL_CONSENT_COUNTS`, `COL_RV_GFA` | Stats NZ column names; 3 typologies | 192–230, 476 | Stats NZ file layout |
| `MIX_HELD_WINDOW`, `DWELLING_SIZE_REF`, `RV_SHARE_REF`, `CALIB_START_YEAR`, `DEMOLITION_CALIB_START` | (2022, 2026); (2023, 2025); (2016, 2025); 1992; 1992 | 232, 512, 468, 239, 285 | author |
| `OVERBUILD_*`, `STARTING_SURPLUS`, `F1_SD_MULTIPLE`, `VACANCY_PARAMETER` | market_excess, '2027', surplus, 0.0, end 2035; carry; 2.0; census_2023 | 363–386 | author |
| `NOWCAST_METHOD`, `NOWCAST_SEASONAL_YEARS`, `NOWCAST_POPULATION`, `CONSENT_DATA_END` | last_12_months; (2010, 2025); True; None | 391–399, 496 | data freeze |
| `CENSUS_UC_CORRECTION`, `SOIL_ON_REPLACEMENT` | True; False | 306, 417 | author |
| `DECARB_MODE`, `DECARB_ITEM_CASE`, `DECARB_A45`, `ACCOUNTING`, `EVENT_TIMING`, `B_SCOPE_START` | horup_item; central; resch; time_resolved; n+1; 1992 | 551–572 | Horup 2025; Resch 2021 |

### 4c. Settings elsewhere

| module | constant | value | note |
|---|---|---|---|
| `engine.py:135` | `CENSUS_DAY_OF_YEAR` | 64 (5 March) | NZ census night |
| `engine.py:224` | base year in the REF half-life formula | `years - 2025` | hard-coded year in the core |
| `pathways.py:84, 95, 97` | `WINDOW`, `REOCCUPATION_YEARS`, `FIRST_LEVER_YEAR` | (2026, 2050); (2027, 2050); 2027 | study window |
| `levers.py:104, 116` | `OBSERVED_YEAR`, adopted window | 2026; by 2035 | RECC (Pauliuk 2024) |
| `levers.py` (L1) | `L1_VARIANTS`, `TL1_SPEED_CENSUS_WINDOW`, `L1_TL_VARIANT`; TL = national 1991 household size (from data, 2.7905) | A/B; (1991, 2023); Medium | Stats NZ |
| `levers.py` (L2) | `L2_TL_COUNTRY`, `L2_VACANCY_FLOOR`; Ambitious = 1986–2023 census minimum (from data) | Switzerland 1.31%; 0.040 | OECD 2024 |
| `levers.py:157` (L3) | `L3_D_AMBITIOUS` | 0.40 | Pellan 2024 (France) |
| `levers.py:134–137` (L4, L5) | `L4_CONSENT_YEARS`, `L4_FULL_STRENGTH_YEAR`, `L5_N_CASES`, `L5_TYPOLOGIES` | (1990, 2025); 2035; 16; 3 typologies | NZ consents and case studies |
| `levers.py:216, 233` (L6) | `L6_S_TL`, `L6_S_AMBITIOUS` | 0.80; 0.59 | DCLG 2010; DLUHC 2022 (England) |
| `levers.py:232` (L7) | `L7_X_AMBITIOUS`; TL = lowest soil order (from factors) | 0.146 | Christoforatos et al. 2026 (Auckland) |
| `levers.py:131, 175` (L8) | `HD_Q`, `L8_SAMPLE_TYPOLOGIES`, `L8_MIN_CASES` | 0.15; Detached, Townhouses; 10 | EU Taxonomy; NZ cases |
| `levers.py:187–193` (L9) | `L9_MEDIANS`, `L9_SITE_ENERGY_CUT_AMBITIOUS`, `L9_CUT` | Kanafani 2023 medians; 0.85 | Denmark; Oslo 2025 |
| `levers.py:228, 455–479` (L10) | `L10_ARCHETYPE`, `L10_K_CEMENT`, `L10_K_STEEL`, `L10_S_MILESTONES`, `L10_TL_CLASSES` | Danish archetypes; 125/850; 400/2945; 8/27/93% | Horup 2025; IEA 2022/2023 |
| `levers.py:236` | `SOURCES` | 21 references | → `packs/nz/levers.csv` (level, value, source) |
| `Building_factors.py:323–332` | `DWELLINGS_PER_CASE`, `TYPOLOGY_OF`, `TYP_ORDER`, `PUBLISHED_SOIL_LW`; soil factor 58.77 kg/m² footprint (sheet 3) | – | NZ case studies; Auckland soils |
| `boundaries.py:95–220` | `T0`, `PB_YEARS`, `AR_BASE_WINDOW`, `HIST_START`, `SSEC_WINDOW`, `SSEC_VALUE_COLUMNS`, `GDP_MEASURE`, `POP_NZ_SOURCE` | 2025; (2026, 2050); (2016, 2025); 1992; … | NZ history and Stats NZ value columns |
| `boundaries.py:81–90` | `SOURCE_PAIRS` (SOS, I_glob), `SOURCE_PAIR` | 6.81E12; 5.58E13 | **global**, not NZ: stays in core (or a global pack) |
| `household_headship.py` | age groups, census years 2013/2018/2023 | – | Stats NZ |
| `naming.py` | reader-facing labels (e.g. "Stats NZ", "2026 overbuild") | – | text: some NZ wording |

Year anchors (2025 base, 2026 observed, 2027 first lever year, 2050 end, census years) appear in many places, often as
literals. Moving them is needed for Layer 2 but is the riskiest part of the move (section 7).

## 5. Design: constant net replacement rate (design only, not implemented)

**What the user sets.** A constant net replacement rate x (% of last year's dwelling stock per year), used instead of
the modelled path. "Net replacement" is the model's own quantity: demolitions minus unconsented additions, the rate the
census dwelling-count identity measures. For scale, from the Reference context:

| rate | value |
|---|---|
| long-run 1991–2023 (= Low) | 0.0589 %/yr (demolition 0.135 % + residual −0.076 %) |
| 2018–2023 (= High) | 0.1733 %/yr |
| Reference path | 0.173 % (2025) → 0.116 % (2035) → 0.079 % (2050) |
| census intervals 1986–2023 | −0.105 % to +0.173 % |

**Where it plugs in.**
1. `engine.replacement_path`: a new branch `'CONST'` that returns `np.full(len(years), x)`. The four existing branches
   are untouched, so every paper path stays bit-identical.
2. `projection.py`: a new setting `REPLACEMENT_CONST_RATE` (None by default), read only when
   `REPLACEMENT_VARIANT == 'CONST'`. `unc_path = rate_path - demolition_rate` works as today: demolition stays at
   0.135 % and the residual absorbs the difference.
3. `RunConfig.replacement`: one choice among `low | reference | high | very_high | constant`, plus `constant_rate`
   (required only for `constant`). The two are mutually exclusive by construction, so a constant rate cannot be
   combined with a modelled path.

**Interactions to handle.**
- **History and calibration are unchanged.** The option is forward only, so the AR budget keeps the Reference base, as
  for Low/High (`AR_BASE_RULE`: "future net replacement only").
- **The observed years 2026–2027** build what was observed in every run. A different rate changes the requirement in
  those years and so the computed overbuild: building moves between the replacement and overbuild bands; the total
  built in 2026–27 does not change. This is the same behaviour as Low/High.
- **L3 (building lifetime) needs a rule.** L3 scales the "surge" `rate_unc − long-run residual` by (1 − w d)
  (`levers.l3_rates`). In all four paper paths the surge is ≥ 0 (checked: minimum surge 0 for LOW, +0.020 pp for REF,
  +0.114 pp for HIGH, +0.100 pp for VHIGH). With x below the long-run rate (0.0589 %) the surge would be negative, and
  L3 would then **raise** replacement, so the lever would add carbon. Options: (a) floor the surge at 0 inside
  `l3_rates` (L3 then acts only on demolition in that case); this cannot change any paper number, as just shown;
  (b) reject x below the long-run rate when L3 is on. Decision D6; I recommend (a).
- **Valid range.** Suggested −0.2 % to +0.5 %/yr. That covers every census interval with margin, and a negative rate
  means more unconsented additions than demolitions, which NZ data show for 1986–1991 and 1996–2006. Outside the range
  the input is refused with a message.
- **Monte Carlo.** There is no precomputed band for a constant rate (the Reference band samples the half-life). The app
  must show "no uncertainty band for this setting".

**Tests (for when it is built).**
1. x = long-run rate reproduces the paper's Low run (Reference, Pathways, TL) **bit for bit**; x = the 2018–2023 rate
   reproduces High bit for bit.
2. Monotonic: cumulative carbon rises with x (grid −0.2 … 0.5 %).
3. Only the replacement-related outputs change: the population, household and factor inputs are identical, and the
   B_AR / B_AtP budgets are identical.
4. With L3 at TL and x below the long-run rate, replacement does not rise (rule D6).
5. The full paper lock still passes with the option present and unused.

## 6. Outputs the app needs from one run

| output | exists? | where |
|---|---|---|
| annual carbon 2026–2050 (total, A1–A3, A4–A5, soil, B2/B4 in window) | yes | `pathways.annual_rows` |
| cumulative carbon 2026–2050 (and by stage) | yes | `pathways.metrics` (`carbon_kt`, `upfront_kt`, `a13_kt`, `a45_kt`, `soil_kt`, `b_inwindow_kt`) |
| LoE AR and AtP (cumulative and annual), budgets | yes | `metrics` (`LoE_AR`, `LoE_AtP`, `B_AR_kt`, `B_AtP_kt`); `annual_rows` |
| demand bands (floor area and carbon, annual and cumulative) | yes | `pathways.band_rows`, `band_annual` (`bands.py`; add up to the total, checked to 1e-9) |
| committed emissions after 2050 (range) | yes | `metrics` (`committed_lower_kt`, `committed_upper_kt`, B2/B4 and C1–C4 parts) |
| floor area, dwellings built, implied vacancy, household size | yes | `metrics`, `annual_rows` |
| lever contributions for the user's own pathway | **partly** | Shapley exists for the paper's fixed games (`pathways.shapley`, generic). For a custom pathway it needs 2^k runs (k = levers switched on): about 1,024 × ~2–3 ms ≈ 3 s for all ten, which is too slow to run on every change. Single-lever deltas (k runs) and the sequential waterfall (`pathways.waterfall`, 10 runs) are fast. Decision D7 |
| uncertainty bands (Monte Carlo) | **only for named runs** | `montecarlo/annual_REF.csv`, `pathways/montecarlo_annual.csv`, `montecarlo_summary.csv`: Reference, Moderate/Ambitious Pathway, TL and the TL sensitivities. None for a custom pathway or a changed option |
| back-cast (cut needed for LoE AR = 1) | yes | `pathways.backcast` |

## 7. Risks to the regression lock and how Step 1 should guard them

- **The lock is a hash of written files.** The paper's lock (`tests/regression_lock.json`) holds the SHA-256 of 34
  deterministic output files. Miletus returns results in memory, so its lock should compare every value **exactly**
  (0 ulp) against the paper's files, read with `float_precision='round_trip'`. Where Miletus writes the same file
  through the same writer it can also compare hashes. This is a byte-level guarantee on the numbers; the file
  formatting is not part of the science.
- **Packages.** pandas/numpy versions change float output (and possibly results). Miletus must pin the paper's exact
  versions.
- **Module globals and `importlib.reload`.** `run_boss` relies on reloading `projection`. If Miletus feeds the pack
  values into the same globals before `main()`, nothing in the logic changes. Rewriting `main()` to take arguments is a
  later refactor, done under the lock.
- **Year literals.** Moving 2025/2026/2027/2050 and the census years into the pack touches many lines across
  `engine`, `levers`, `pathways`, `boundaries` and `projection`. Do it one module per commit, with the full lock after
  each.
- **Paper outputs as inputs.** `pathways.boundaries()` reads `outputs/data/aesa/annual.csv`, and `levers.resolve` reads
  derived files. In Miletus these become `precomputed/nz/` built by an offline script, with a test that the script
  reproduces the paper's files.

**Minor finding (comment only, no effect on numbers).** `projection.py:299` says "dwellings completed … = 0.95 x
consents" while the code uses `COMPLETION_RATE` (0.945). This is a stale comment, not a science issue. Noted, not
changed.

## 8. Decisions needed before Step 1

| id | decision | recommendation | alternative |
|---|---|---|---|
| D1 | Which paper version Miletus copies | v5.0.0 branch at `f8d21fb`, and you tag it `v5.0.0` in the paper repo so the provenance note can cite a tag | the tag `v4.10.2` (older L1-TL definition and pool rule) |
| D2 | Replacement choices in the beta | Low / Reference / High as the brief says, with Very High also offered and labelled "sensitivity, not adopted" (it is in the paper) | hide Very High |
| D3 | AR budget when completion rate, lag or carbon factors change | follow the paper's shared-parameter rule: recompute the AR base, keep SOS and AtP fixed (section 3) | hold the AR budget at the paper value (simpler for users, but the LoE differs from the paper's own sensitivity rows) |
| D4 | Lever values after a Reference change (rate, lag, replacement, factors, decarbonisation) | hold the paper's resolved lever values and apply them to the new context, as the paper does for Low/High and the Monte Carlo | re-resolve per context (+2.3 s; not the paper's method) |
| D5 | "Custom value" for a lever | λ ∈ [0, 1] between Reference and Ambitious for every lever (the paper's own rule, tested by `lambda_sweep.csv`); plus a native value for the one-number levers L2, L3, L6, L7, allowed between Reference and TL | native values for every lever (path-shaped levers L1, L8, L9, L10 would need a new definition) |
| D6 | L3 with a constant replacement rate below the long-run rate | floor the surge at 0 in `levers.l3_rates` (no paper number changes) | refuse that combination |
| D7 | Lever contributions for a custom pathway | single-lever deltas and the sequential waterfall live; exact Shapley on request (~3 s) | exact Shapley on every change |
| D8 | Carbon-factor editing granularity | multipliers by typology × stage (A1–A3, A4–A5, B2/B4) applied to the whole path; the UI shows kg/m² | by material group too (6 groups; more inputs, same method) |
| D9 | Context caching for the app | cache Reference contexts by their settings (LRU). One rebuild ≈ 0.9 s with held lever values (D4) | precompute a grid (rate 0.93–0.96 × lag 0, 15–19 × 4 replacement × 2 decarbonisation) |
