# Interface text changes, version 1.2.0

Every user-facing string changed in Step 6 (item 3), as the user reads it: before → after. Placeholders in angle
brackets stand for values filled in by the app. Rules: one short sentence for notes and statuses; what the user
needs, once; no method explanations or validation history outside About → How Miletus works; the Glossary's
terms. Scientific statements, numbers, citations and the About method text are unchanged.

The option notes of the Model page were the RunConfig field descriptions; those stay as the documentation of
each field (docs/RESULTS_SCHEMA.md, the run record, the tooltips of "Settings of this run") and the page now has
its own short notes (app/content.py, MODEL_HELP).

| # | Page | Element | Before | After |
|---|---|---|---|---|
| 1 | Model | Published Scenarios note | Run the four scenarios exactly as published. Each button resets every setting — levers, adoption, replacement, overbuild absorption, completion rate and lag, carbon factors and budget — to that scenario and runs it. | Each button resets every setting to the published scenario and runs it. |
| 2 | Model | Set all levers to: note | Changes the ten lever settings only; it does not run and keeps every other option. | Sets the ten levers only; press Run to apply. |
| 3 | Model | Levers note | Set each lever to a named level, or to Custom: a share of the way from the Reference (0 %) to the Theoretical Limit (100 %), year by year. L2 (vacancy) is the exception: its Custom setting runs from the Reference to Ambitious. Custom settings between the named levels are exploratory. | Choose a level for each lever, or Custom for a value in between (exploratory). |
| 4 | Model | L2 Custom note (removed; the slider label gives the range) | This lever has no Reference-to-TL slider: at TL it also re-houses the dwellings it frees, which no setting below TL does, so a blend would jump at TL. | (removed) |
| 5 | Model | Overbuild Absorption, first note | When the dwellings built in 2026 beyond demand (the overbuild surplus, fixed by the stock data) are taken up. by2035 is the model rule (logistic, D23); by2030, by2045 and never are the published sensitivity cases. never: the surplus stays vacant and new building is not reduced. A year 2028-2045 gives the same logistic curve ending that year (a Miletus option). | When the dwellings built in 2026 beyond demand are taken up; each one taken up is one new dwelling not built. |
| 6 | Model | Adoption note | When the levers reach full strength. by2035 is the default (RECC). A year 2028-2050 gives the same S-curve ending that year. | Default by 2035 (RECC); another year (2028–2050) uses the same S-curve, ending that year. |
| 7 | Model | Replacement note | How many existing dwellings are demolished and replaced each year (net of unconsented additions). REF: the recent rate returns to the long-run rate (half-life 10 years). LOW: the long-run rate (1991-2023) from now. HIGH: the 2018-2023 rate stays. VHIGH: Very high (sensitivity, not adopted): the census-interval trend continues. CONST: a constant rate you set (constant_rate_pct; a Miletus option). | Low: the long-run rate (1991–2023). Reference: the recent rate returns to the long-run rate (half-life 10 years). High: the 2018–2023 rate stays. Very high (sensitivity, not adopted): the census-interval trend continues. |
| 8 | Model | Constant rate note | Constant net replacement rate in % of the dwelling stock per year (0-1), used only with replacement CONST. For scale: Low is 0.059 %/yr and High 0.173 %/yr. Kept as the decimal entered (send it as text for full precision). | For scale: Low is 0.059 %/yr, High 0.173 %/yr. |
| 9 | Model | Carbon: decarbonisation note | True: material and construction carbon fall over time (Horup et al. 2025 item paths; Resch et al. A4-A5). False: held at 2025 technology. | On: material and construction carbon fall over time (Horup et al. 2025 item paths; Resch et al. A4–A5). Off: held at 2025 technology. |
| 10 | Model | Carbon: multipliers note | Scale the present-day carbon factors by typology and stage. Missing typologies stay at 1. Changing them also changes the AR budget. | Scale the present-day carbon factors by typology and stage; changing them also changes the AR budget. |
| 11 | Model | Reporting window note | Last year of the reporting window 2026 to window_end: the carbon and the budgets are summed over it and the verdict, cards and LoE use it. The model always runs to 2050; committed emissions after 2050 are shown only for the 2050 window. | The carbon, the budgets, the verdict and the value boxes cover this window; committed emissions after 2050 show for 2026–2050 only. |
| 12 | Model | Carbon budget note | Which carbon budget the level of exceedance (LoE) is shown against: AR (acquired rights: the sector keeps its past share) or AtP (ability to pay); both are always computed. user: your own budget (user_budget_total_kt or user_budget_kt; a Miletus option, exploratory). | AR keeps the sector’s past share; AtP shares by wealth and is much smaller. |
| 13 | Model | Completion rate note (merged with the lag note) | Share of consented floor area that is actually built (default: 0.945, tested 0.93-0.96). Changing it also changes the AR budget (the history behind the budget is rebuilt). | Defaults: 0.945 (tested 0.93–0.96) and 17 months (tested 0, 15, 19). Changing either also changes the AR budget. |
| 14 | Model | Consent lag note (merged into the note above) | Months from consent to completion (default: 17, tested 0, 15, 19). Also changes the AR budget. | (removed: merged) |
| 15 | Model | Overbuild Absorption, second note | The size of the surplus is fixed by the census, stock and consent data (dwellings built since the 2023 census, or already in the consent pipeline, beyond household demand); this option only sets when it is taken up. Each surplus dwelling taken up is one new dwelling not built. The carbon budgets do not change (they are built from past building only). A run with another timing than 2035 has no uncertainty band: the Monte Carlo was set up with the 2035 rule. By 2030, by 2045 and never were published for the Reference without levers only; with levers or another year the run is exploratory. | The carbon budgets do not change. Other timings have no uncertainty band; with levers on they are exploratory, and another year always is. |
| 16 | Model | Your own budget note | Your own budget is a Miletus option: the run is marked exploratory. A total is spread evenly over the 25 years on the annual chart (labelled so); a shorter reporting window takes its share of the years. A file needs the columns year and budget_kt with a number of at least 0 for every year 2026–2050; it is checked, never filled in, and kept in the run record. The acquired-rights and ability-to-pay budgets are still shown beside it. | A total is spread evenly over 2026–2050. A file needs the columns year and budget_kt, with a value of at least 0 for every year 2026–2050 (see the template). |
| 17 | Results | Stale-run note | Settings have changed since this run. Press Run on the Model page to update. | Settings changed. Press Run to update. |
| 18 | Results | Validated flag | Validated setting (matches the published reference analysis) | Validated setting: matches the published analysis. |
| 19 | Results | Exploratory flag | Exploratory setting (outside the tested range / Miletus option) Why: <reasons>. | Exploratory setting: <reasons>. |
| 20 | Results | Flag: AR budget changed | The acquired-rights budget changed: <before> → <after> kt CO2e (2026–2050), because <settings> changed the history it is built from. | Acquired-rights budget changed by <settings>: <before> → <after> kt CO2e (2026–2050). |
| 21 | Results | Flag: no band yet (local mode; removed, the Uncertainty card says it) | No uncertainty band yet for this run: you can compute one below (about N min). | (removed) |
| 22 | Results | Uncertainty card, no band (hosted) | Uncertainty band not available for this combination (the runs that carry one are listed below). Approximate bands scaled from them were tested and did not pass validation, so none is shown. + note below listing every run with a band | No uncertainty band for this combination. |
| 23 | Results | Uncertainty card note (below a band; the full list stays in About → How Miletus works → Uncertainty) | Exact precomputed bands: the published scenarios; every single lever, strategy group (Avoid, Switch, Improve) and Pathway at moderate, ambitious or TL, with the levers at full strength by 2030, 2035 or 2045; and, by 2035 with the other levers at Reference, every pair of levers and every combination within one strategy group at those levels, and each lever at a custom value of 0.25, 0.5 or 0.75 (exactly). Every other option must be at its default. Precomputed uncertainty bands cover 2026–2050 and the acquired-rights and ability-to-pay budgets only. [local only:] For a shorter reporting window, or the share of draws within your own budget, run the full uncertainty: it gives the window total of every draw. | Precomputed bands cover 2026–2050 with the AR and AtP budgets; About lists the runs that have one. |
| 24 | Results | Uncertainty card, band shown | Carbon 2026–2050: median X kt, 90 % range A–B kt. The band is drawn on the annual chart and as the error bar on the cumulative chart. | Carbon 2026–2050: median X kt, 90 % range A–B kt. |
| 25 | Results | Uncertainty card, option rules the band out | Uncertainty band not available for this run. The Monte Carlo varies population, dwelling size, the completion rate, the carbon factors and the replacement path together; it cannot be run with the same method when <setting> (<reason>). | No uncertainty band for this run: <setting>. |
| 26 | Results | Uncertainty card, shorter window or own budget (hosted) | The precomputed band covers 2026–2050 (drawn on the annual chart). + note | The uncertainty band covers 2026–2050 only. + note |
| 27 | Results | Uncertainty card, another run in progress (local) | No uncertainty band for this run yet. An uncertainty run for another of your runs is in progress. When it ends, come back to this run to start its own; or cancel the other one. [button] Cancel the other uncertainty run | Another of your uncertainty runs is in progress. [button] Cancel it |
| 28 | Results | Uncertainty card, offer (local) | No precomputed band for this run. / The precomputed band covers 2026–2050 (drawn on the annual chart); for <window> [and your own budget] it needs the full Monte Carlo. — followed by: The full Monte Carlo runs the 5 000 published draws with the published method; the app stays usable meanwhile. | No precomputed band for this run. / The precomputed band covers 2026–2050 only. |
| 29 | Results | Full-uncertainty button while running (local) | Running the 5 000 draws… | Running the uncertainty… |
| 30 | Results | Uncertainty queue status (local) | Another uncertainty run is in progress — you are next in line (about N s). Yours starts by itself when it is free. | Waiting: you are next in line (about N s). |
| 31 | Results | Toast (local) | Uncertainty run finished: the band is drawn. | Uncertainty band ready. |
| 32 | Results | Error message (local) | The uncertainty run stopped before it finished (the server may not have enough memory for it: it needs about 2.5 GB). The run itself is not affected. | The uncertainty run stopped before it finished. Your run is not affected. |
| 33 | Results | Error message (local) | The uncertainty run failed; please try again. | The uncertainty run failed. Try again. |
| 34 | Results | Band source (Uncertainty card and annual chart) | Uncertainty: the published Monte Carlo (5 000 draws). | Uncertainty: the published Monte Carlo. |
| 35 | Results | Band source (Uncertainty card and annual chart) | Uncertainty: computed by Miletus with the published method (5 000 draws, precomputed). | Uncertainty: computed with the published method (precomputed). |
| 36 | Results | Band source (Uncertainty card and annual chart, local) | Uncertainty: computed by Miletus with the published method (5 000 draws, in this session). | Uncertainty: computed with the published method (in this session). |
| 37 | Results | Material chart, runs with L8 | Material breakdown is not shown for runs with L8 (material carbon): L8 lowers material carbon through one ratio on all materials together (a quantile of case-study ratios), with no material composition, so a split would need a new assumption. See carbon by life-cycle stage. | Material breakdown is not shown for runs with L8 (material carbon); see carbon by life-cycle stage. |
| 38 | Results | Lever contributions, no lever | No lever is on: there is nothing to attribute. | No lever is on. |
| 39 | Results | Shapley note, precomputed | Exact Shapley split, precomputed for this run (identical to the published shapley.csv \| computed by Miletus with the published method). Order-free; the step-by-step chart depends on order. | Exact Shapley split (precomputed). |
| 40 | Results | Shapley note, to compute | N runs, about S s. Order-free; the step-by-step chart depends on order. | About S s (N runs). |
| 41 | Results | Shapley table note, precomputed (removed: the note above says it) | Precomputed offline. | (removed) |
| 42 | Results | Downloads note | The CSV files hold every field, the diagnostics included. The run record holds every setting, the model and data versions and the notes on this run; the run can be repeated from it. Every chart has a camera button (top right) to download it as PNG. | The run record holds what is needed to repeat the run; each chart’s camera button saves it as PNG. |
| 43 | Results | All results note | Hover a result for its meaning. The diagnostics and the re-occupation mechanics are in the CSV download. | Hover a result for its meaning; the CSV holds every field. |
| 44 | Results | Settings of this run note | Every setting of the run, as the run record and the share link hold it. Hover a setting for its meaning. | Hover a setting for its meaning. |
| 45 | Results | More results: per person and per dwelling note | Per person: the embodied carbon of new housing divided by New Zealand's population (Stats NZ median projection, as in the model), per year. Per new dwelling: divided by the dwellings built. Upfront is A1–A5 and soil carbon; all carbon adds the maintenance and replacement (B2/B4) of the dwellings built since 2026, so in a single year it is not one dwelling's footprint. The period row sums the years of the reporting window. | Upfront: A1–A5 and soil carbon. All carbon also includes the maintenance and replacement (B2/B4) of every dwelling built since 2026. The first row is the whole reporting window. |
| 46 | Results | Share dialog | This link opens Miletus with the settings of the run shown and runs it: | This link opens Miletus with this run’s settings: |
| 47 | Results | Share dialog note | Or click the link to select it, then copy it. The page address in your browser is the same link. | The page address in your browser is the same link. |
| 48 | Compare | Empty page | No run saved yet. Run something, then press “Save this run” on the Results page (up to 4 runs). | No saved runs yet. Press “Save this run” on the Results page (up to 4). |
| 49 | Compare | Window note | Every figure but the lever contributions is for the reporting window set on the Model page, 2026–2050. [Some runs were run with another window (…); they are shown here over this one.] | Figures are for 2026–2050, the reporting window on the Model page. [Runs made with another window are shown over this one.] |
| 50 | Compare | Waterfall note | Lever contributions are for 2026–2050, as on the Results page; one scale for every run. Key: … | Lever contributions: 2026–2050, one scale for every run. Key: … |
| 51 | Glossary | Term (the pages say "uncertainty band") | Monte Carlo band | Uncertainty band (Monte Carlo) |

Reviewed and left unchanged (already one short statement, or a scientific or method text): the chart titles, axes
and hover texts (app/charts.py); the static fallback page; the loading screen ("Loading Miletus…"); the pause
overlay ("Paused to save resources — click to continue", and the note on saved runs); the verdict text (a result,
"of 5 000 draws"); About → How Miletus works and the band coverage list; the reference values (hidden by
default); the field descriptions of the run record and schema, shown as tooltips under "Settings of this run". The
progress text of an uncertainty run started in this session ("Preparing the draws…") shows only when the
on-demand uncertainty is on (local), never in hosted mode.

# Interface text changes, version 1.3.1

Step 8. Glossary entries are listed separately in docs/GLOSSARY_CHANGES.md.

| # | Page | Element | Before | After |
|---|---|---|---|---|
| 1 | Model | Section title | Levers | Policy Intervention Levers |
| 2 | Getting Started | How to use it, Choose. | On the Model page, set the levers that shape the stock's trajectory … | On the Model page, set the Policy Intervention Levers that shape the stock's trajectory … |
| 3 | About | What's new | The whole CHANGELOG.md | One sentence per version (1.0.0: First release. 1.1.0: Exact uncertainty bands for lever pairs, within-strategy combinations and halfway slider values. 1.2.0–1.3.1: Appearance, logo and wording; no change to results.) and "Full change log: CHANGELOG.md in the repository" |
| 4 | Results | Run status (moved from the box above the value boxes into Settings of this run) | Validated setting: matches the published analysis. / Exploratory setting: <reasons>. | Chip "Published" + "Matches the published analysis." / chip "Exploratory" + "<Reasons>." |
| 5 | Results | Downloads | (no window line) | Every CSV starts with a line stating the release, the run and the reporting window (D41) |
| 6 | Results | Shorter reporting window: hidden results | The precomputed band covers 2026–2050 only. | Carbon <years>, uncertainty range: Available for 2026–2050 only. The chart shows the annual band. (and the same note under All results for committed emissions, shares, households not formed and diagnostics) |
| 7 | Results | Budget share used up | not before 2050 / … reaches NZ housing's 2026–2050 share | not by <end> / … reaches NZ housing's <window> share |
| 8 | Model | Budget and reporting window, help | The carbon, the budgets, the verdict and the value boxes cover this window; committed emissions after 2050 show for 2026–2050 only. | Every result shown covers this window only; results that exist only for 2026–2050 are hidden with a note. |
| 9 | Glossary | Whole page | One list of 17 terms | Four sections (Key terms, Policy Intervention Levers, Budgets and results, Uncertainty and methods), 44 entries; each new or changed entry with its source in docs/GLOSSARY_CHANGES.md |

# Interface text changes, version 1.4.0

Step 9.

| # | Page | Element | Before | After |
|---|---|---|---|---|
| 1 | About | How Miletus works | (text only) | The detailed model diagram (moved from Getting Started, unchanged), with "Scroll sideways to see the whole diagram." on screens narrower than 948 px |
| 2 | Getting Started | How the model works | The detailed model diagram | Three steps: 1. Start "New Zealand’s housing stock and population trends from 2026." 2. Change "Choose Policy Intervention Levers, how far (Moderate to Theoretical Limit) and how fast (full strength by 2030, 2035 or 2045)." 3. See "Embodied carbon to 2050 against New Zealand housing’s share of the carbon budget." |
| 3 | Getting Started | Two ways to cut carbon (new) | — | Schematic labels: "Carbon per m² built" (materials, construction, site soil, maintenance); "Floor area built, 2026–2050"; "Total carbon = floor area × carbon per m²"; "Budget share: every combination on this line uses exactly the budget"; "within the budget"; "Avoid — build less floor area (L1–L5)"; "Switch and Improve — build with less carbon per m² (L6–L10)"; "Illustration, not to scale". Below it: "Levers shrink the rectangle; the aim is to bring its corner below the red line." |
| 4 | Results, Compare | Where this run sits (new) | — | Caption: "Below the red line = within that budget." Note: what the floor area and carbon per m² are, and that each budget curve joins every combination that uses exactly that budget |
| 5 | About | What's new | (1.3.1 first) | New first line: "1.4.0: Explainer diagrams on Getting Started; new “Where this run sits” chart; no change to results." |

# Interface text changes, version 1.4.1

Step 10.

| # | Page | Element | Before | After |
|---|---|---|---|---|
| 1 | Getting Started | How the model works | Three steps (Start, Change, See) | The detailed model diagram of 1.3.1, unchanged, with two additions: above the LEVERS column "You choose: which levers, how far (Moderate → Theoretical Limit), how fast (full strength by 2030, 2035 or 2045)"; under step 5, with an arrow from it, a box in ink outline "Result: embodied carbon 2026–2050 against the budget share you pick (LoE, budget-use year, uncertainty)". "Scroll sideways to see the whole diagram." on screens narrower than 948 px. The diagram's accessible name gives both additions |
| 2 | Getting Started | Two ways to cut carbon | 860 px wide; the Avoid arrowhead touched its label | Same labels, caption and meaning; redrawn for about 620 px (half the diagram) with text at 14–16 units, so it stays at 12 px or more; "Total carbon = floor area × carbon per m²" on three lines; the Avoid label clears its arrowhead. Phones: unchanged (full width, key below the plot) |
| 3 | About | How Miletus works | The detailed model diagram and "Scroll sideways to see the whole diagram." (1.4.0) | (removed: the diagram is on Getting Started again; the About page is as in 1.3.1 apart from What's new) |

# Interface text changes, version 1.4.2

Step 11. Getting Started and About are restored from git to their state at the v1.3.1 release (merge 6520ae9).

| # | Page | Element | Before | After |
|---|---|---|---|---|
| 1 | Getting Started | How the model works | The 1.3.1 diagram with "You choose: …" above the levers, a "Result: …" box under step 5, the phone hint "Scroll sideways to see the whole diagram." and, below, "Two ways to cut carbon" with its labels and caption (1.4.0–1.4.1) | The 1.3.1 diagram only, as released in 1.3.1 |

# Interface text changes, version 1.5.0

Step 12. Items 1 and 2: the reduction by driver (D45). Item 3, the formal wording across the app, follows in its own table below.

| # | Page | Element | Before | After |
|---|---|---|---|---|
| 1 | Results | Card title | Where this run sits | Floor area and carbon intensity; subtitle "Cumulative over the reporting window" |
| 2 | Results | Reduction from Reference by driver (new chart) | — | Bars "Less floor area (sufficiency)" and "Less carbon per m² (efficiency)"; x-axis "kt CO2e, 2026–<end>"; legend "Increase in carbon" when an effect adds carbon; hover "Reduction/Increase <n> kt CO2e", "<n> % of the total change". Caption: "Split by LMDI decomposition (Ang 2004). The per-lever split is shown under Lever contributions." |
| 3 | Results | Reference run, in place of the chart | — | This run is the Reference, so there is no change from the Reference to split. |
| 4 | Glossary | Uncertainty and methods | — | New entries: LMDI decomposition, Sufficiency, Efficiency (text in docs/GLOSSARY_CHANGES.md) |
| 5 | About | How Miletus works, Levers | … An adoption ramp sets how fast they reach full strength. | … An adoption ramp sets how fast they reach full strength. Results and Compare split each run’s change in embodied carbon from the Reference into less floor area (sufficiency) and less carbon per m² (efficiency) by the LMDI decomposition (Ang 2004). |
| 6 | About | References | — | Method reference. Ang, B.W. (2004). Decomposition analysis for policymaking in energy: which is the preferred method? Energy Policy 32(9), 1131–1139. |
| 7 | Compare | Where the saved runs sit (chart title) | Where the saved runs sit, 2026–<end> | Section heading "Floor area and carbon intensity", subtitle "Cumulative over the reporting window"; chart title "Reporting window 2026–<end>" |
| 8 | Compare | Reduction from Reference by driver (new chart) | — | One group per saved run, bars "Less floor area (sufficiency)" and "Less carbon per m² (efficiency)", same axis, legend, hover and caption as on Results |
| 9 | Compare | Saved runs that are the Reference (new note) | — | The saved run “<name>” is the Reference run, so there is no change from the Reference to split. (several: The saved runs “<a>” and “<b>” are the Reference run, …) |

## Item 3: formal wording

Rules applied: titles are descriptive noun phrases in sentence case; no conversational or second-person text; instructions in direct form; one term for the budget the user enters ("user-defined budget"). Scientific statements, numbers, citations and method text are unchanged. A text that appears in several places is listed once, with every place named.

| # | Page | Element | Before | After |
|---|---|---|---|---|
| 10 | Getting Started | Heading | How to use it | Steps |
| 11 | Getting Started | Heading above the diagram | How the model works | Model structure |
| 12 | Getting Started | Step 1 heading | Choose. | Settings. |
| 13 | Getting Started | Step 3 heading | Compare & Share. | Comparison and sharing. |
| 14 | Getting Started | Diagram, budget chip | your own budget | user-defined budget |
| 15 | Getting Started | Diagram, label above the budget chips | your choice of budget | choice of budget |
| 16 | Model | Card title | Published Scenarios | Published scenarios |
| 17 | Model | Section title | Overbuild Absorption | Overbuild absorption |
| 18 | Model | Section title | Completion Rate & Consent Lag | Completion rate and consent lag |
| 19 | Model | Budget option | Your own budget (Miletus option, exploratory) | User-defined budget (Miletus option, exploratory) |
| 20 | Model | Field label | Your budget, total 2026–2050 (kt CO2e) | User-defined budget, total 2026–2050 (kt CO2e) |
| 21 | Model | Field label | Your budget by year (CSV or Excel) | User-defined budget by year (CSV or Excel) |
| 22 | Model | Error message | Enter your own budget: the total for 2026–2050 in kt CO2e. | Enter the user-defined budget: the total for 2026–2050 in kt CO2e. |
| 23 | Model | Error message | Upload your budget file (columns year and budget_kt, …) | Upload the budget file (columns year and budget_kt, …) |
| 24 | Model | Field names in error messages | Your budget; Your budget file | User-defined budget; User-defined budget file |
| 25 | Model | Run status | Run complete — see Results | Run complete. Open Results |
| 26 | Results | Card title | Why the floor area is built: demand bands | Demand bands |
| 27 | Results | Annual and cumulative charts, legend and bar label; Floor area and carbon intensity, budget curve | Your budget (spread evenly) / Your budget | User-defined budget (spread evenly) / User-defined budget |
| 28 | Results | LoE value box | LoE, your budget | LoE, user-defined budget |
| 29 | Results | Settings of this run, Budget row and run descriptions | your own (budget) | user-defined (budget) |
| 30 | Results | Settings of this run, row name | Your budget | User-defined budget |
| 31 | Results | Exploratory-setting reason | your own carbon budget | a user-defined carbon budget |
| 32 | Results | Floor area and carbon intensity, caption | Below the red line = within that budget. | Below a budget line: within that budget. |
| 33 | Results | Lever contributions, chart title | Each lever alone: carbon saved, 2026–<end> | Carbon saved by each lever alone, 2026–<end> |
| 34 | Results | Lever contributions, chart title | Step by step (PAS 2080 order): carbon 2026–<end> | Carbon after each lever in PAS 2080 order, 2026–<end> |
| 35 | Results | Uncertainty, status | Another of your uncertainty runs is in progress. | Another uncertainty run of this session is in progress. |
| 36 | Results | Uncertainty, queue status | Waiting: you are next in line / you are number <n> in line (about … s). | Waiting: next in the queue / number <n> in the queue (about … s). |
| 37 | Results | Toast | The uncertainty run stopped before it finished. Your run is not affected. | The uncertainty run stopped before it finished. The results of the run are not affected. |
| 38 | Results | Share link, dialog title | Share this run | Share link |
| 39 | Results | Share link, note | The page address in your browser is the same link. | The address in the browser shows the same link. |
| 40 | Results | Toast after a failed copy | Copying did not work here: the link is selected, copy it with Ctrl+C or ⌘C | The link could not be copied automatically. It is selected: copy it with Ctrl+C or ⌘C. |
| 41 | Results | Save run, dialog title | Save this run | Saved run |
| 42 | Results | Save run, field label | Name this run | Name of the run |
| 43 | Results | Toast when four runs are saved | You can keep 4 runs: remove one on the Compare page first. | Up to 4 runs can be saved. Remove one on the Compare page first. |
| 44 | More results | Heading | Beside reference values | Comparison with reference values |
| 45 | Compare | Page title (with and without saved runs) | Compare runs | Comparison of saved runs |
| 46 | Compare | Chart title | Lever contributions per run, step by step (PAS 2080 order): carbon 2026–<end> | Carbon after each lever in PAS 2080 order, per run, 2026–<end> |
| 47 | Glossary | Ramp (adoption) | … by 2030 and by 2045 are tested; or a year you choose) | … by 2030 and by 2045 are tested; or another year) |
| 48 | About | Introduction | … runs the published model unchanged and lets you change its options and levers; … | … runs the published model unchanged and allows its options and levers to be changed; … |
| 49 | About | Heading | Based on | Underlying analysis |
| 50 | About | Heading | How Miletus works | Method |
| 51 | About | Method, paragraph heading | What it covers, and what not | Scope |
| 52 | About | Method, Uncertainty | … a full Monte Carlo on demand is available when you run Miletus locally (see the README). | … a full Monte Carlo on demand is available when Miletus is run locally (see the README). |
| 53 | About | Heading | What’s new | Version history |
| 54 | About | Feedback link | Found a problem or have an idea? Open an issue on GitHub. | Report a problem or suggest a change: open an issue on GitHub. |
| 55 | About | Privacy | … We count anonymous visits … For each run we also count which lever levels … | … It counts anonymous visits … For each run it also counts which lever levels … |
| 56 | About and footer | Heading and footer link | How to cite | Citation (the page anchor stays #how-to-cite, so older links still work) |
| 57 | All pages | Error shown in place of an output | Something went wrong while drawing this part. Change a setting or press Run again. | This output could not be drawn. Change a setting or press Run again. |
| 58 | All pages | Pause overlay | Paused to save resources — click to continue | Session paused to save resources. Click to continue. |
| 59 | All pages | Pause overlay, note | Your saved run / Your <n> saved runs for Compare cannot be restored; the current settings will be. | The saved run / The <n> saved runs for Compare cannot be restored; the current settings will be restored. |
| 60 | Settings schema | Descriptions of budget and user_budget_total_kt, user_budget_kt, replacement | your own budget …; Your own budget, one total …; Your own budget by year …; a constant rate you set | a user-defined budget …; User-defined budget, one total …; User-defined budget by year …; a constant rate set by the user |

Checked and left as they are:

- Page names in the navigation (Getting Started, Model, Results, Compare, Glossary, About) and the term "Policy Intervention Levers" are names, set in earlier steps; they keep their capitals.
- Scenario and level names (Reference, Moderate Pathway, Ambitious Pathway, Theoretical Limit) are names.
- No exclamation marks, emojis or the words "magic", "journey", "let's", "simply" or "powerful" were found in any interface text (app/, miletus/ and the JavaScript in app/app.py).
- CSV headers: the first line of every CSV ("# Miletus NZ <version>: reporting window 2026-<end>; every value covers these years only.") and the column names were already plain; unchanged.
- "Plastics & paint" is the model's material category (PLASTICS & PAINT) and stays as it is.
- README.md and the static fallback page are not part of the app's interface; they are unchanged.
