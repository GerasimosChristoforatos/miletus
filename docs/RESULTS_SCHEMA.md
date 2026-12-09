# Results schema: what `run(config)` returns

`miletus.run.run(config)` returns a `RunResult`. This page lists every field, its unit, and what it means in plain
language. The app uses these as labels and help text.

**Where the meanings come from.** The paper has no column dictionary. Each meaning below is written from the code
that computes the field: `pathways.metrics` and `pathways.annual_rows` in `miletus/core/pathways.py` for the paper
columns, and `miletus/run.py` and `miletus/flags.py` for the Miletus fields. The column names are the paper's
published names (`pathways/runs.csv`, `pathways/annual.csv`; `naming.columns`).

**Conventions.**

* **Window:** 2026–2050 inclusive, unless a field says otherwise.
* **Carbon units:** kt CO2e (1 kt = 10^6 kg).
* **Floor area:** Mm2 (10^6 m2) of gross floor area.
* **Scope:** new residential buildings in New Zealand within the model scope (detached, townhouses, apartments).
  Retirement villages are outside the scope, except in `dwellings_built_all_categories`.
* **Shares:** fractions 0–1, not percentages.
* **Paper diagnostic:** marks a check the paper reports to show its accounting holds.
* **Label:** the short name the app shows. The meaning is the app's help text. Rows that list several fields give
  one label per field, separated by " / ".
* **What the app shows:** every field except those marked *Paper diagnostic* and those in sections marked
  *(CSV only)*. All fields are in the CSV download.

## 1. Top-level fields

| Field | Label | Type / unit | Meaning |
|---|---|---|---|
| `config` | Settings | `RunConfig` | The options of this run, after validation. Defaults are the paper's Reference. |
| `run_label` | Run | text | The paper's name for the run where it is one of the paper's runs: `REF`, `LOW`, `HIGH`, `VHIGH`, `L4-tl`, `S1-ambitious`, `pathway-moderate`, `pathway-ambitious-by2045`, `TL`. Otherwise `custom: …`, listing the levers. With the constant rate it is `CONST`. |
| `metrics` | Totals | dict | The run's totals and indicators (section 2). These are the same columns as one row of the paper's `pathways/runs.csv`. |
| `annual` | By year | table, one row per year 2026–2050 | Year-by-year values (section 3). These are the same columns as the paper's `pathways/annual.csv`. |
| `budget` | Budget shown | `'AR'` or `'AtP'` | The carbon budget the user chose to view (the AESA sharing principle). Both budgets are always computed. |
| `loe` | Level of exceedance | ratio | The level of exceedance against the chosen budget: `metrics['LoE_AR']` or `metrics['LoE_AtP']`. |
| `flags` | Notes on this run | dict | Everything the app must tell the user about this run (section 4). |
| `mc_band` | Uncertainty band | dict or `None` | The precomputed Monte Carlo uncertainty band of this run (section 5). `None` when no band exists for this exact run. |
| `mc_band_annual` | Uncertainty band by year | table or `None` | Annual carbon (kt CO2e/yr) of the same Monte Carlo: `carbon_kt_p5` … `carbon_kt_p95` and `carbon_kt_mean` by `year`. `None` when no band exists. |
| `bands` | Demand bands | table, one row per demand band | New floor area (Mm2) and carbon (kt CO2e) 2026–2050 split by why it is built: population growth, smaller households, extra space, vacancy, the 2026 overbuild, demolition replacement, the recent replacement surge, and the negative bands (overbuild absorbed, unconsented additions, vacancy released, released dwellings), plus maintenance (B2, B4). The bands add up to the run's floor area and carbon. Same as the paper's `pathways/bands.csv` (in scope). |
| `bands_annual` | Demand bands by year | table, one row per year and band | The same split by year (the paper's `pathways/bands_annual.csv`). |
| `seconds` | Run time | s | Time this call took. |

## 2. `metrics`: totals 2026–2050

### Identification

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `run` | Run | text | Same as `run_label`. |
| `scenario` | Replacement path | text | The replacement path: `REF`, `LOW`, `HIGH`, `VHIGH` or `CONST`. |
| `setting` | Level | text | `reference`, `moderate`, `ambitious`, `tl` (theoretical limit), or `custom`. |
| `levers` | Levers on | text | The levers that are on, with their levels (for example `L2:tl+L5:0.3`). Empty when no lever is on. |
| `adoption` | Adoption | text | The adoption ramp: when the levers reach full strength (for example `by2035`). |

### Floor area and dwellings

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `floor_area_Mm2` | New floor area | Mm2 | New floor area built 2026–2050. |
| `floor_area_2027_2050_Mm2` | New floor area 2027–2050 | Mm2 | The same, 2027–2050 only. |
| `dwellings_built` | New dwellings | dwellings | New dwellings built 2026–2050, in scope (floor area ÷ dwelling size, by year). |
| `dwellings_built_all_categories` | New dwellings, all categories | dwellings | New dwellings built 2026–2050, all categories including retirement villages. It adds up: dwellings for new households; the vacancy allowance on them; the change in vacancy; net replacement of existing dwellings, which is demolitions, minus dwellings added without a building consent (the paper's "Unconsented additions", a negative amount calibrated on 1991–2023), plus any recent replacement surge above the long-run rate (the Reference path's surge fades with a 10-year half-life) and a fading gap between modelled and observed 2025 building; and, from 2026, building already in the pipeline beyond that requirement (see `overbuild_excess_dwellings`). |
| `dwellings_built_min_year` | Fewest dwellings in a year | dwellings/yr | The lowest yearly number of dwellings built, over both counts above. *Paper diagnostic* (checks that no year is negative). |
| `mean_dwelling_size_m2` | Mean new-dwelling size | m2/dwelling | Floor area ÷ dwellings built, 2026–2050. |
| `mean_household_size_2050` | Household size 2050 | persons/household | Population ÷ households in 2050. |
| `brownfield_share` | Brownfield share | share | Share of new floor area 2026–2050 on land that causes no soil carbon loss (brownfield, replacement sites). |
| `replacement_share` | Replacement share | share | Share of new floor area 2026–2050 that replaces demolished dwellings on the same site. |

### Carbon

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `carbon_kt` | Embodied carbon | kt CO2e | **Total embodied carbon 2026–2050.** Upfront carbon of the buildings built 2026–2050, plus their maintenance and replacement events that fall inside 2026–2050. |
| `upfront_kt` | Upfront carbon | kt CO2e | Upfront carbon: materials (A1–A3), transport and construction (A4–A5), and soil carbon loss. |
| `a1a3_kt` | Materials (A1–A3) | kt CO2e | Materials, product stage (A1–A3). |
| `a4a5_kt` | Construction (A4–A5) | kt CO2e | Transport to site and construction (A4–A5). |
| `soil_carbon_loss_kt` | Soil carbon loss | kt CO2e | Carbon lost from soil when greenfield land is built on. |
| `maintenance_kt` | Maintenance (B2, B4) | kt CO2e | Maintenance and replacement of parts during use (B2, B4) of the 2026–2050 buildings, falling inside 2026–2050. |
| `carbon_excl_soil_kt` | Carbon without soil | kt CO2e | `carbon_kt` without soil carbon loss. |
| `carbon_per_m2_kg` | Carbon per m2 | kg CO2e/m2 | `carbon_kt` ÷ floor area built. |
| `carbon_per_dwelling_t` | Carbon per dwelling | t CO2e/dwelling | `carbon_kt` ÷ dwellings built (in scope). |

### Committed carbon after 2050

Carbon that the 2026–2050 buildings will still cause after 2050. It is a range, not a single number. The upper
bound uses 2025 carbon factors. The lower bound uses 2050 factors, held constant. It is reported beside the budget
comparison and is not part of `carbon_kt`.

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `committed_lower_kt`, `committed_upper_kt` | Committed after 2050, low / Committed after 2050, high | kt CO2e | Total committed carbon after 2050: maintenance and replacement (B2, B4) plus end of life (C1–C4). Lower and upper bound. |
| `committed_b2b4_lower_kt`, `committed_b2b4_upper_kt` | Committed B2, B4, low / Committed B2, B4, high | kt CO2e | The maintenance and replacement (B2, B4) part. |
| `committed_c1c4_lower_kt`, `committed_c1c4_upper_kt` | Committed C1–C4, low / Committed C1–C4, high | kt CO2e | The end-of-life (C1–C4) part. |
| `committed_c1c4_held_share` | C1–C4 share held at 2025 | share | Share of end-of-life carbon whose factors are held at 2025 in both bounds (the carbon-bearing material classes). Only the energy part differs between the bounds. |

### Carbon budget (AESA) and level of exceedance

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `B_AR_kt` | Budget, acquired rights | kt CO2e | The sector's carbon budget 2026–2050 under **acquired rights**: the sector keeps its past share of the safe operating space (Horup et al. 2025, Eq. 1). Changes with completion rate, completion lag and carbon-factor level (see `flags.ar_budget`). |
| `B_AtP_kt` | Budget, ability to pay | kt CO2e | The budget 2026–2050 under **ability to pay**: a share of the global space by final consumption expenditure (Hjalsted et al. 2021, Eq. 6). |
| `LoE_AR`, `LoE_AtP` | LoE, acquired rights / LoE, ability to pay | ratio | **Level of exceedance:** total carbon 2026–2050 ÷ total budget 2026–2050 (a ratio of sums). 1 means the budget is used exactly. 2 means twice the budget. |
| `remaining_reduction_AR`, `remaining_reduction_AtP` | Further cut needed, AR / Further cut needed, AtP | share | The further cut in carbon needed to meet the budget: 1 − 1/LoE. Negative when the run is already within the budget. |

### Households and vacancy

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `stock_vacancy_2050` | Stock vacancy 2050 | share | The vacancy rate assumed for the stock in 2050 (the lever L2 setting). |
| `vacancy_change_dwellings` | Dwellings from vacancy change | dwellings | Change in dwellings needed because the vacancy rate changes, 2026–2050. Negative means fewer dwellings built. |
| `households_released` | Households not formed | households | Fewer households formed because household size rises: the sum of the yearly falls in households, 2026–2050. |

### Re-occupation and overbuilding (lever mechanics) *(CSV only)*

These fields show how the demand levers (household size, vacancy, extra space) work through the dwelling stock.
Most are *paper diagnostics*.

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `implied_vacancy_min`, `implied_vacancy_2035`, `implied_vacancy_2050`, `implied_vacancy_max` | Implied vacancy, min / Implied vacancy 2035 / Implied vacancy 2050 / Implied vacancy, max | share | Vacancy implied by the physical stock: 1 − households ÷ dwellings standing (including surplus and released dwellings not yet re-occupied). Minimum, in 2035, in 2050, and maximum over 2026–2050. |
| `vacancy_released_dwellings` | Vacant dwellings re-used | dwellings | Vacant dwellings brought back into use by a lower vacancy rate, 2026–2050, including any left over at the end. |
| `households_min_change` | Smallest yearly change in households | households/yr | The smallest yearly change in households. Negative means households fall in some year. |
| `households_fall_years` | Years households fall | list of years | Years in which households fall. |
| `released_tl1`, `released_tl2` | Released, TL1 / Released, TL2 | dwellings | Dwellings released for re-occupation in the theoretical-limit runs: from falling households (TL1) and from lower vacancy (TL2). |
| `released_overbuild_pooled` | Overbuild pooled | dwellings | Surplus dwellings from past overbuilding, added to the re-occupation pool. |
| `reoccupied` | Re-occupied | dwellings | Released dwellings that are re-occupied instead of building new ones, 2026–2050. |
| `reoccupied_overbuild` | Re-occupied overbuild | dwellings | The part of `reoccupied` that comes from past overbuilding. |
| `G_plus` | Need re-occupation can cover | dwellings | Total positive new-dwelling need in the re-occupation years: the most re-occupation could cover. |
| `reoccupation_share` | Re-occupation share | share | Share of that need met by re-occupation: min(released, need) ÷ need. |
| `reoccupation_binding_years` | Years release binds | list of years | Years in which the released dwellings run out before the planned share is met. |
| `surplus_vacant_2050` | Surplus vacant 2050 | dwellings | Released or surplus dwellings still vacant in 2050. |
| `overbuild_excess_dwellings` | Overbuild | dwellings | Dwellings built beyond what households need (overbuilding), 2026–2050. It arises in the pipeline years 2026–2027, where completions come from consents already issued (observed building minus the requirement). After 2027 the gap of the last pipeline year fades geometrically and is negligible after about 2038. In the Reference, 2026–2027 hold about three quarters of the total. |
| `overbuild_absorbed_dwellings` | Overbuild absorbed | dwellings | Overbuilt dwellings later absorbed, reducing new building. |
| `overbuild_payback_carried_2050` | Overbuild left 2050 | dwellings | Overbuilt dwellings not yet absorbed at the end of 2050. |
| `overbuild_cap_binding_years` | Years absorption cap binds | list of years | Years in which the cap on absorbing overbuilt dwellings binds. |
| `negative_gross_years` | Years with negative need | list of years | Years in which gross new-dwelling need is negative (no building that year). |
| `zero_building_years` | Years with no building | list of years | Years 2027–2050 with no new dwellings (all categories). |
| `l4_held_typology_years` | L4 held (typology-years) | count | Typology-years in which lever L4 (extra space) has no effect, because the dwelling size is already at or below the occupied area (L4 never takes a dwelling below its occupied area). |
| `D_minus_occ_min_m2` | Size minus occupied area, min | m2 | Smallest (dwelling size − occupied area per dwelling). *Paper diagnostic.* |
| `size_minus_occupied_min_m2` | Size minus occupied area by typology, min | m2 | The same check by typology. *Paper diagnostic.* |
| `extra_clip_max_m2` | Clipped floor area, max | m2 | Largest floor area clipped where dwelling size falls below the occupied area. *Paper diagnostic* (0 means no clipping). |

Lists of years are text, separated by `;`. They are empty when no year qualifies.

### Comparison with the Reference

The paper's `runs.csv` also has `delta_*_vs_reference_pct` columns. `run()` does not return these, because they
compare two runs. The app computes them from two results if needed.

## 3. `annual`: one row per year 2026–2050

The columns `run`, `scenario`, `carbon_kt`, `upfront_kt`, `a1a3_kt`, `a4a5_kt`, `soil_carbon_loss_kt`,
`maintenance_kt`, `floor_area_Mm2`, `dwellings_built`, `dwellings_built_all_categories`, `released_tl1`,
`released_tl2`, `reoccupied`, `brownfield_share` and `vacancy_change_dwellings` mean what they mean in section 2,
for that one year.

The remaining columns:

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `year` | Year | year | Calendar year. |
| `dwelling_size_m2` | New-dwelling size | m2/dwelling | Mean size of new dwellings that year. |
| `occupied_area_m2` | Occupied area per dwelling | m2/dwelling | Occupied floor area per dwelling: persons per household × floor area per person. |
| `implied_vacancy` | Implied vacancy | share | Vacancy implied by the physical stock that year (as in section 2). |
| `stock_vacancy` | Stock vacancy | share | The vacancy rate assumed for the stock that year. |
| `overbuild_excess` | Overbuild | dwellings | Dwellings overbuilt that year. |
| `overbuild_payback` | Overbuild absorbed | dwellings | Overbuilt dwellings absorbed that year. |
| `vacancy_released_used` | Vacant dwellings re-used | dwellings | Vacant dwellings brought into use that year. |
| `households` | Households | households | Households that year. |
| `household_size` | Household size | persons/household | Population ÷ households. |
| `B_AR_kt`, `B_AtP_kt` | Budget, acquired rights / Budget, ability to pay | kt CO2e/yr | The year's carbon budget under acquired rights and ability to pay. |
| `LoE_AR`, `LoE_AtP` | LoE, acquired rights / LoE, ability to pay | ratio | The year's carbon ÷ the year's budget. |

## 4. `flags`: what the app must tell the user

| Field | Label | Type | Meaning |
|---|---|---|---|
| `ar_budget_changed` | AR budget changed | true/false | The acquired-rights budget differs from the paper's default. This happens when completion rate, completion lag or carbon-factor level changes, because the budget is built from the sector's own history (decision D3). |
| `ar_budget` | AR budget, old and new | dict | Old and new budget values: `default_I_sec_base_kg` and `I_sec_base_kg` (the sector's base-period yearly impact, kg CO2e/yr), `default_B_AR_kt_2026_2050` and `B_AR_kt_2026_2050` (kt CO2e), and `reasons` (the options that changed it; empty when unchanged). |
| `outside_paper_range` | Outside the paper's tested range | list | Every option set outside the range the paper tested. Each entry has `option`, `value` and `tested` (the paper's tested range, as text). Empty when all options are inside. The tested ranges: completion rate 0.93–0.96; completion lag 0–19 months; adoption end year 2030–2045; carbon-factor multipliers from the lowest to the highest single case study of each typology (the paper scales all stages together); constant replacement rate from the lowest to the highest yearly rate of the paper's Low, Reference, High and Very High paths. |
| `mc_band_available` | Uncertainty band available | true/false | A precomputed Monte Carlo band exists for this exact run (section 5). |
| `mc_band_run` | Band of run | text or `None` | The name of that band: `REF`, `pathway-moderate`, `pathway-ambitious` or `TL`. |
| `miletus_option_used` | Miletus option used | true/false | An option the paper does not have is on. |
| `miletus_options` | Miletus options on | list of text | Which ones: the constant replacement rate (D15); an adoption end year other than 2030, 2035 or 2045 (D13); carbon-factor multipliers that differ between stages (D8); decarbonisation off combined with levers (S1-1). |

## 5. `mc_band`: Monte Carlo uncertainty band

The Monte Carlo is run offline (decision D7). It uses 5,000 draws of the uncertain inputs, with a fixed seed. The
paper's own pathway Monte Carlo (`pathways_mc.py`) is copied unchanged, and its output is in
`precomputed/nz/data/pathways/montecarlo_summary.csv`. Bands exist only for the Reference, the Moderate and
Ambitious Pathways and the theoretical limit (TL), with every other option at its default. For any other run,
`mc_band` is `None` and `flags.mc_band_available` is false.

`mc_band` is a dict keyed by quantity: `carbon_kt`, `floor_area_Mm2`, `LoE_AR`, `LoE_AtP`, `committed_lower_kt`,
`committed_upper_kt`. The Reference also has the B2/B4 and C1–C4 parts of committed carbon. Each quantity holds:

| Field | Label | Unit | Meaning |
|---|---|---|---|
| `mean` | Mean | as the quantity | Mean over the 5,000 draws. |
| `p5`, `p25`, `p50`, `p75`, `p95` | 5th percentile / 25th percentile / Median / 75th percentile / 95th percentile | as the quantity | Percentiles: 90 % of draws lie between `p5` and `p95`, and half between `p25` and `p75`. `p50` is the median. |
| `probability_LoE_at_most_1` | Chance within budget | share or `None` | For `LoE_AR` and `LoE_AtP`: the share of draws that stay within the budget. `None` for other quantities. |
