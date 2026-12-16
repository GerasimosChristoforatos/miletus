# What's new in Miletus

A release that changes any published or computed result is marked **Results change**. Such a release always raises the version, and the version is stated in every run record.

## 1.5.0 (2026-12-16)

1.5.0: Sufficiency/efficiency decomposition (LMDI) on Results and Compare; formal wording; no change to model results.

- **Results:** the card "Where this run sits" is now "Floor area and carbon intensity" (cumulative over the reporting window). The scatter takes half the card on desktop; beside it (below it on phones) a new chart, "Reduction from Reference by driver", splits the change in embodied carbon from the Reference into less floor area (sufficiency) and less carbon per m² (efficiency) by the additive LMDI-I decomposition (Ang 2004), from the same totals as the scatter. The two parts add up exactly to the total change. For the Reference run a note takes the chart's place (decision D45).
- **Compare:** the same pair: the scatter with one point per saved run, and grouped bars (sufficiency and efficiency for each saved run against the Reference), for the reporting window of the page.
- **Formal wording:** titles are descriptive noun phrases in sentence case, body text is neutral, and the budget the user enters is called the "user-defined budget" throughout; every change is listed in docs/TEXT_CHANGES.md (decision D46).
- **Glossary:** new entries LMDI decomposition, Sufficiency and Efficiency. **About:** one sentence on the decomposition under Method, and the method reference (Ang 2004).
- **Model results:** unchanged. The scatter's two zero labels at the origin no longer overlap.

## 1.4.2 (2026-12-15)

1.4.2: Getting Started diagram restored to the v1.3.1 version; no change to results.

- **Getting Started:** restored from git to the 1.3.1 release: the "How the model works" diagram with no additions. The three steps (1.4.0), the "You choose" line and the result box (1.4.1) and "Two ways to cut carbon" are removed, with the code, styles and tests used only by them (decision D44).
- **About:** as in 1.3.1 (unchanged since 1.4.1).
- **Results and Compare:** "Where this run sits" is unchanged.

## 1.4.1 (2026-12-15)

1.4.1: Full model diagram restored on Getting Started with the user's choices and result marked; no change to results.

- **Getting Started:** the detailed model diagram of 1.3.1 is back in place of the three steps, drawn as before. Two additions mark the user's path: above the levers, "You choose: which levers, how far (Moderate → Theoretical Limit), how fast (full strength by 2030, 2035 or 2045)"; under step 5, with an arrow from it, a result box: "Result: embodied carbon 2026–2050 against the budget share you pick (LoE, budget-use year, uncertainty)" (decision D43). "Two ways to cut carbon" stays under it, with the same meaning, at about half the diagram's width on desktop; its Avoid label no longer touches its arrowhead.
- **About:** the copy of the diagram added in 1.4.0 is removed.

## 1.4.0 (2026-12-15)

1.4.0: Explainer diagrams on Getting Started; new 'Where this run sits' chart; no change to results.

## 1.3.1 (2026-12-11)

1.3.1: Layout, reporting window and Glossary. The 2026–2050 results and every published number are unchanged; with a reporting window shorter than 2050, every result shown now covers that window only (**Results change for windows shorter than 2050**).

- **Reporting window (decision D41):** with a window ending in 2030, 2035 or 2040, the annual charts end at the window's last year (budgets, bands and Compare included); totals, value boxes, LoE, the year the budget share is used up, per-person and per-dwelling results, materials, stages, band shares, the waterfall and the lever contributions are window totals (Shapley computed exactly for the window on request). Results that exist only for 2026–2050 are hidden with "Available for 2026–2050 only.": the 2026–2050 uncertainty range of the total (the stored percentiles cannot be summed over fewer years), committed emissions after 2050, brownfield and replacement shares, households not formed and the model diagnostics. CSV downloads hold the window's years only and state the window in their first line. In earlier versions some of these covered 2026–2050 whatever the window.
- **Results page:** the run's status is a chip (Published / Exploratory) with its one-line explanation under Settings of this run, in place of the large status box; the run summary bar spans the page; the (i) settings box shows one line per lever and option.
- **Model page:** the Published Scenario buttons are dark grey with white text, like Run; the levers section, renamed Policy Intervention Levers, starts closed; Overbuild Absorption sits directly above Completion Rate & Consent Lag.
- **Glossary:** rewritten for policy readers in four sections (Key terms, Policy Intervention Levers, Budgets and results, Uncertainty and methods), 44 entries; each new or changed entry and its source in docs/GLOSSARY_CHANGES.md.
- **Getting Started and About:** the results box is removed from the model diagram; What's new gives one sentence per version and links to this file (decision D40).
- **Fix:** the "Each lever alone" and Shapley bar charts had too little height for one or two levers (bars squashed, a label lost).

## 1.3.0 (2026-12-11)

1.3.0: New logo, black/white/red colour system and typography; no change to results or texts.

- **Logo:** the new Miletus logo (light version on light backgrounds, dark version on the navbar); new favicon and touch icon.
- **Colours:** white pages, the navbar and footer in the logo's black, red for the limit only (the logo, the budget lines, the navbar rule and the active tab); no blue. The chart colours are unchanged (decision D38).
- **Type:** headings in Source Serif 4, the logo's typeface; body and charts in Inter; one type scale on every page (decision D39).

## 1.2.0 (2026-12-11)

1.2.0: New logos, colour system and shorter interface text; no change to results.

- **Logos:** the new wide and square logos; the favicon and the touch icon are made from the square logo.
- **Colours:** the interface uses the logo's navy for headings, links, the active tab and the Run button, neutral greys and a warm off-white for the rest; the lever groups are marked by their strategy colour and name. The chart colours are unchanged (decision D37).
- **Text:** shorter notes and messages on every page, in the Glossary's terms; method explanations stay in About (docs/TEXT_CHANGES.md).

## 1.1.0 (2026-12-10)

1.1.0: exact uncertainty bands for lever pairs, within-strategy combinations and halfway slider values; sole-author citation for Miletus.

- **Uncertainty:** exact Monte Carlo bands (the published method, 5 000 draws) also for every pair of levers and every combination within a strategy group (Avoid L1–L5, Switch L6–L8, Improve L9–L10) at moderate, ambitious or TL, and for each lever at a custom value of 0.25, 0.5 or 0.75, the others at Reference, by 2035 (decision D36). No published number changes.
- **Usage counts:** each run counts its lever levels and adoption timing anonymously (no other setting), so the combinations people run most can get exact bands next.
- **Citation:** Miletus NZ is cited with one author, in the same form as the model.

## 1.0.0 (2026-12-10)

First public release.

- **Model:** runs the New Zealand model housing-carbon-pathways-nz (Christoforatos 2026), from the analysis in Christoforatos & Pickering (in preparation) (model version 5.0.0), unchanged. The four published scenarios reproduce the published numbers exactly.
- **Levers:** ten levers (Avoid, Switch, Improve), with the adoption ramp, the overbuild absorption timing, your own carbon budget and a reporting window to 2030, 2035, 2040 or 2050.
- **Results:**
  - the level of exceedance (LoE) under acquired rights and ability to pay, and the year the budget share is used up;
  - demand bands, life-cycle stages, materials and lever contributions (step by step and Shapley);
  - per person and per new dwelling, and reference values.
- **Uncertainty:** exact Monte Carlo bands (5 000 draws, the published method) for the published scenarios and, precomputed, for every single lever, strategy and Pathway at moderate, ambitious and TL, with the levers at full strength by 2030, 2035 or 2045. Other runs can compute a band with the full Monte Carlo when the app runs locally; the hosted app does not offer it. Approximate bands for other runs were tested and did not pass validation, so none is shown.
- **Compare:** saved runs side by side.
- **Sharing and downloads:** share links, CSV downloads and the run record.
- **Documentation fixes:** paper status (in preparation), licences (LICENSE-DATA for Miletus's own outputs), How to cite, and the uncertainty text in About.

## Backlog

- Reference values pending verification of primary sources.
