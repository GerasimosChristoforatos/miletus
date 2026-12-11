# What's new in Miletus

A release that changes any published or computed result is marked **Results change**. Such a release always raises the version, and the version is stated in every run record.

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
