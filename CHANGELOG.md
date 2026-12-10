# What's new in Miletus

A release that changes any published or computed result is marked **Results change**. Such a release always raises the version, and the version is stated in every run record.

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
