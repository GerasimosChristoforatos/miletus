"""Miletus app (Shiny for Python). The app calls run(config) and the result helpers of the miletus package only;
labels and help text come from docs/RESULTS_SCHEMA.md and the RunConfig field descriptions. No model logic here.

Start:  python -m shiny run app/app.py --port 8000
"""
from __future__ import annotations

import os
import sys
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(APP_DIR)
for p in (APP_DIR, REPO):
    if p not in sys.path:
        sys.path.insert(0, p)

import plotly                                                   # noqa: E402
from pydantic import ValidationError                            # noqa: E402
from shiny import App, reactive, render, ui                     # noqa: E402

import charts as CH                                             # noqa: E402
import mapping as M                                             # noqa: E402
import schema as S                                              # noqa: E402
from miletus import contributions as C                         # noqa: E402
from miletus import levers_native as LN                         # noqa: E402
from miletus import record as REC                               # noqa: E402
from miletus.config import (COMPLETION_LAG_MAX, COMPLETION_LAG_MIN, COMPLETION_RATE_MAX, COMPLETION_RATE_MIN,  # noqa: E402
                            CONST_RATE_MAX_PCT, CONST_RATE_MIN_PCT, LEVERS, MULTIPLIER_MAX, MULTIPLIER_MIN,
                            RAMP_END_MAX, RAMP_END_MIN, STAGES, TYPOLOGIES, RunConfig)
from miletus.run import run                                     # noqa: E402
from miletus.views import display_bands                         # noqa: E402

import levers as LV                                             # noqa: E402  (paper core: lever and strategy names)

PLOTLY_JS = os.path.join(os.path.dirname(plotly.__file__), 'package_data')
DEF = M.defaults()
DESC = {k: (f.description or '') for k, f in RunConfig.model_fields.items()}
STRATEGY_LABEL = {'S1': 'Avoid (L1–L5)', 'S2': 'Switch (L6–L8)', 'S3': 'Improve (L9, L10)'}


# ================================================================ helpers ====
def help_(text):
    return ui.p(text, class_='text-muted small mb-2')


def fig_html(fig):
    return ui.HTML(fig.to_html(full_html=False, include_plotlyjs=False, config=dict(displaylogo=False)))


def fmt(name, v):
    if v is None:
        return '–'
    if isinstance(v, str):
        return v or '–'
    u = S.unit(name)
    if abs(v) < 5e-10:
        v = 0.0                                   # no '-0.00' from rounding noise
    if u == 'share':
        return f'{100 * v:.1f} %'
    if u == 'ratio':
        return f'{v:.2f}'
    if abs(v) >= 100:
        return f'{v:,.0f}'
    return f'{v:,.2f}'


def native_text(L, level):
    """The native values a lever level produces (levers_native.native_display), in short."""
    d = LN.native_display(L, level)
    v = d['values']
    if isinstance(v, dict) and v and all(isinstance(k, int) for k in v):
        ys = [y for y in (2030, 2035, 2050) if y in v]
        vals = ', '.join(f'{y}: {v[y]:.3g}' for y in ys)
    elif isinstance(v, dict):
        vals = ', '.join(f'{k}: {x:.3g}' if isinstance(x, (int, float)) else f'{k}: …' for k, x in v.items())
    else:
        vals = f'{v:.4g}'
    return f'{d["parameter"]} → {vals}'


# ================================================================ UI ====
def lever_row(L):
    name = LV.LEVER_NAMES[L]
    custom = [ui.input_slider(f'lam_{L}', 'λ (0 = Reference, 1 = Ambitious)', 0, 1, DEF[f'lam_{L}'], step=0.01)]
    if L in LN.ONE_NUMBER:
        info = LN.ONE_NUMBER[L]
        custom.append(ui.div(
            ui.input_numeric(f'nat_{L}', f'or enter the {info["parameter"]} ({info["unit"]})', None, step=0.1),
            ui.input_action_button(f'natuse_{L}', 'Use this value', class_='btn-sm btn-outline-secondary'),
            ui.output_text(f'natinfo_{L}'), class_='mb-2'))
    custom.append(ui.output_text(f'natv_{L}'))
    return ui.card(
        ui.card_header(f'{L} {name}'),
        ui.input_radio_buttons(f'lv_{L}', None, M.LEVEL_CHOICES, selected=DEF[f'lv_{L}'], inline=True),
        ui.panel_conditional(f"input.lv_{L} === 'custom'", *custom),
        class_='mb-2')


def mult_grid():
    rows = [ui.tags.tr(ui.tags.th(''), *[ui.tags.th(s) for s in STAGES])]
    for t in TYPOLOGIES:
        rows.append(ui.tags.tr(ui.tags.td(t), *[
            ui.tags.td(ui.input_numeric(M.mult_id(t, s), None, DEF[M.mult_id(t, s)], min=MULTIPLIER_MIN,
                                        max=MULTIPLIER_MAX, step=0.05, width='110px')) for s in STAGES]))
    return ui.tags.table(*rows, class_='table table-sm w-auto')


def preset_bar():
    singles = {f'{L}:{lev}': f'{L} {LV.LEVER_NAMES[L]} – {M.LEVEL_CHOICES[lev]}'
               for L in LEVERS for lev in ('moderate', 'ambitious', 'tl')}
    strategies = {f'{P}:{lev}': f'{STRATEGY_LABEL[P]} – {M.LEVEL_CHOICES[lev]}'
                  for P in LV.STRATEGIES for lev in ('moderate', 'ambitious', 'tl')}
    return ui.card(
        ui.card_header('Ready-made runs'),
        ui.div(ui.input_action_button('p_ref', 'Reference', class_='btn-outline-dark me-1 mb-1'),
               ui.input_action_button('p_mod', 'Moderate Pathway', class_='btn-outline-dark me-1 mb-1'),
               ui.input_action_button('p_amb', 'Ambitious Pathway', class_='btn-outline-dark me-1 mb-1'),
               ui.input_action_button('p_tl', 'Theoretical Limit (TL)', class_='btn-outline-dark me-1 mb-1')),
        ui.layout_columns(
            ui.div(ui.input_select('p_strategy', 'Strategy', strategies, width='100%'),
                   ui.input_action_button('p_strategy_go', 'Set', class_='btn-sm btn-outline-dark')),
            ui.div(ui.input_select('p_single', 'Single lever', singles, width='100%'),
                   ui.input_action_button('p_single_go', 'Set', class_='btn-sm btn-outline-dark')),
            col_widths=(6, 6)),
        help_('A ready-made run sets the lever controls below; other options are kept. Press Run to compute.'))


page_model = ui.nav_panel(
    'Model and levers',
    ui.div(ui.input_action_button('run', 'Run', class_='btn-primary btn-lg me-2'),
           ui.output_text('status', inline=True), class_='my-3'),
    preset_bar(),
    ui.accordion(
        ui.accordion_panel('Levers', help_(DESC['levers']), *[lever_row(L) for L in LEVERS]),
        ui.accordion_panel(
            'Adoption',
            ui.input_radio_buttons('ramp_choice', 'Levers reach full strength', M.RAMP_CHOICES,
                                   selected=DEF['ramp_choice']),
            ui.panel_conditional("input.ramp_choice === 'year'",
                                 ui.input_numeric('ramp_year', 'Year', DEF['ramp_year'], min=RAMP_END_MIN,
                                                  max=RAMP_END_MAX, step=1)),
            help_(DESC['ramp'])),
        ui.accordion_panel(
            'Replacement',
            ui.input_radio_buttons('replacement', 'Net replacement of existing dwellings', M.REPLACEMENT_CHOICES,
                                   selected=DEF['replacement']),
            ui.panel_conditional("input.replacement === 'CONST'",
                                 ui.input_text('const_rate', f'Constant rate, % of the stock per year '
                                               f'({CONST_RATE_MIN_PCT:g}–{CONST_RATE_MAX_PCT:g})',
                                               DEF['const_rate'])),
            help_(DESC['replacement']), help_(DESC['constant_rate_pct'])),
        ui.accordion_panel(
            'Construction',
            ui.input_numeric('completion_rate', 'Completion rate (share of consented floor area built)',
                             DEF['completion_rate'], min=COMPLETION_RATE_MIN, max=COMPLETION_RATE_MAX, step=0.005),
            help_(DESC['completion_rate']),
            ui.input_numeric('completion_lag_months', 'Months from consent to completion',
                             DEF['completion_lag_months'], min=COMPLETION_LAG_MIN, max=COMPLETION_LAG_MAX, step=1),
            help_(DESC['completion_lag_months'])),
        ui.accordion_panel(
            'Carbon',
            ui.input_switch('decarbonisation', 'Decarbonisation of materials and construction',
                            DEF['decarbonisation']),
            help_(DESC['decarbonisation']),
            ui.h6('Carbon-factor multipliers (1 = the paper)'), mult_grid(), help_(DESC['factor_multipliers'])),
        ui.accordion_panel(
            'Budget',
            ui.input_radio_buttons('budget', 'Carbon budget to compare against', M.BUDGET_CHOICES,
                                   selected=DEF['budget']),
            help_(DESC['budget'])),
        open=['Levers'], multiple=True))

page_results = ui.nav_panel(
    'Results',
    ui.div(ui.input_action_button('run2', 'Run', class_='btn-primary me-2'), ui.output_text('status2', inline=True),
           class_='my-3'),
    ui.output_ui('flags'),
    ui.output_ui('headline'),
    ui.layout_columns(ui.card(ui.output_ui('fig_annual')), ui.card(ui.output_ui('fig_cumulative')),
                      col_widths=(7, 5)),
    ui.layout_columns(ui.card(ui.output_ui('fig_bands_floor')), ui.card(ui.output_ui('fig_bands_carbon')),
                      col_widths=(6, 6)),
    ui.card(ui.card_header('Lever contributions'),
            ui.output_ui('contrib'),
            ui.div(ui.output_ui('shapley_btn', inline=True), ui.output_text('shapley_note', inline=True),
                   class_='my-2'),
            ui.output_ui('shapley_out')),
    ui.card(ui.card_header('Downloads'),
            ui.div(ui.download_button('dl_results', 'Results (all fields, CSV)', class_='me-2 mb-1'),
                   ui.download_button('dl_annual', 'By year (CSV)', class_='me-2 mb-1'),
                   ui.download_button('dl_bands', 'Demand bands by year (CSV)', class_='me-2 mb-1'),
                   ui.download_button('dl_record', 'Run record (JSON)', class_='me-2 mb-1')),
            help_('The CSV files hold every field, the paper diagnostics included. The run record holds every '
                  'setting, the model and data versions and the notes on this run; the run can be repeated from '
                  'it.')),
    ui.card(ui.card_header('All results'), ui.output_ui('table')))

page_about = ui.nav_panel(
    'About',
    ui.div(
        ui.h3('Miletus'),
        ui.p('Miletus is an open platform for exploring the embodied carbon of new housing against a carbon budget. '
             'It runs the model of the paper below, unchanged, and lets you change its options and levers.'),
        ui.h5('Layers and tiers'),
        ui.tags.ul(
            ui.tags.li('Layer 1 (this app): New Zealand, the paper model as published, with its options.'),
            ui.tags.li('Layer 2 (planned): other countries through country packs.'),
            ui.tags.li('Tier 1: this beta, the options and levers shown here. Tier 2: finer options (for example '
                       'material groups). Tier 3: the full offline study, including the Monte Carlo.')),
        ui.p('With every option at its default, Miletus reproduces the paper’s published numbers exactly; the test '
             'suite checks this on every change. Options the paper does not have are marked on the results page.'),
        ui.h5('The paper'),
        ui.p('Christoforatos, G. (2026). New Zealand new residential floor area and embodied carbon, 2026–2050: '
             'projection, planetary-boundary layer (AESA) and pathways. Model version 5.0.0 '
             '(GerasimosChristoforatos/Pathway-Paper, commit f8d21fb).'),
        ui.h5('How to cite'),
        ui.p('Cite the paper model above and Miletus: Christoforatos, G. (2026). Miletus. DOI: [placeholder].'),
        ui.h5('Acknowledgment'),
        ui.p('[BRANZ acknowledgment: placeholder]'),
        class_='container', style='max-width: 900px'))

app_ui = ui.page_navbar(
    page_model, page_results, page_about,
    id='nav', title='Miletus (beta)',
    header=ui.head_content(ui.tags.script(src='plotly/plotly.min.js'),
                           ui.tags.style('.card-header{font-weight:600} .flag{margin-bottom:.4rem}')),
    fillable=False)


# ================================================================ server ====
def server(input, output, session):
    lam_override = reactive.value({})          # {lever: exact lambda} from a native-unit entry
    shap = reactive.value(None)

    def inputs():
        return {k: input[k]() for k in M.INPUTS}

    # ---- presets: set the lever controls ----
    def set_levers(levels):
        for L in LEVERS:
            ui.update_radio_buttons(f'lv_{L}', selected=levels.get(L, 'reference'))
        lam_override.set({})

    @reactive.effect
    @reactive.event(input.p_ref)
    def _p_ref():
        set_levers({})

    @reactive.effect
    @reactive.event(input.p_mod)
    def _p_mod():
        set_levers(LV.pathway_levers(LV.PATHWAY, 'moderate'))

    @reactive.effect
    @reactive.event(input.p_amb)
    def _p_amb():
        set_levers(LV.pathway_levers(LV.PATHWAY, 'ambitious'))

    @reactive.effect
    @reactive.event(input.p_tl)
    def _p_tl():
        set_levers({L: 'tl' for L in LEVERS})

    @reactive.effect
    @reactive.event(input.p_strategy_go)
    def _p_strategy():
        P, lev = input.p_strategy().split(':')
        set_levers(LV.pathway_levers(P, lev))

    @reactive.effect
    @reactive.event(input.p_single_go)
    def _p_single():
        L, lev = input.p_single().split(':')
        set_levers({L: lev})

    # ---- custom levers: native units ----
    for L in LEVERS:
        def make(L=L):
            if L in LN.ONE_NUMBER:
                scale = LN.ONE_NUMBER[L]['display_scale']

                @reactive.effect
                @reactive.event(input[f'natuse_{L}'])
                def _use():
                    v = input[f'nat_{L}']()
                    if v is None:
                        return
                    try:
                        lam = LN.lam_from_native(L, float(v) / scale)
                    except ValueError as e:
                        ui.notification_show(str(e), type='error', duration=8)
                        return
                    lam_override.set({**lam_override(), L: lam})
                    ui.update_slider(f'lam_{L}', value=round(lam, 2))

                @reactive.effect
                @reactive.event(input[f'lam_{L}'])
                def _slider():
                    o = lam_override()
                    if L in o and round(o[L], 2) != input[f'lam_{L}']():
                        lam_override.set({k: x for k, x in o.items() if k != L})

                @output(id=f'natinfo_{L}')
                @render.text
                def _natinfo():
                    o = lam_override()
                    lo, hi = LN.native_value(L, 'reference') * scale, LN.native_value(L, 'ambitious') * scale
                    base = f'Reference {lo:.3g}, Ambitious {hi:.3g} {LN.ONE_NUMBER[L]["unit"]}. '
                    return base + (f'In use: λ = {o[L]:.6g} from the value entered.' if L in o else '')

            @output(id=f'natv_{L}')
            @render.text
            def _natv():
                lam = lam_override().get(L, input[f'lam_{L}']())
                return 'Produces: ' + native_text(L, float(lam))
        make()

    # ---- the run ----
    @reactive.calc
    @reactive.event(input.run, input.run2, ignore_none=False)
    def result():
        shap.set(None)
        with reactive.isolate():
            cfg_kwargs = M.config_from_inputs(inputs(), lam_override())
        try:
            cfg = RunConfig(**cfg_kwargs)
        except ValidationError as e:
            return dict(error='; '.join(x['msg'] for x in e.errors()))
        t = time.perf_counter()
        r = run(cfg)
        single = C.single_lever(cfg) if C.active_levers(cfg) else None
        wf = C.waterfall(cfg) if C.active_levers(cfg) else None
        pre = C.precomputed_shapley(cfg)            # the Pathways and TL: precomputed, shown at once
        return dict(r=r, cfg=cfg, single=single, wf=wf, shap_pre=pre, seconds=time.perf_counter() - t)

    @reactive.effect
    @reactive.event(input.run)
    def _go_results():
        ui.update_navset('nav', selected='Results')

    def status_text():
        res = result()
        if 'error' in res:
            return 'Not run: ' + res['error']
        return f'Showing: {res["r"].run_label} (computed in {res["seconds"]:.2f} s)'

    @render.text
    def status():
        return status_text()

    @render.text
    def status2():
        return status_text()

    def need():
        res = result()
        if 'error' in res:
            return None
        return res

    @render.ui
    def flags():
        res = result()
        if 'error' in res:
            return ui.div(ui.strong('The settings could not be run: '), res['error'], class_='alert alert-danger')
        r = res['r']
        f = r.flags
        items = []
        if f['ar_budget_changed']:
            a = f['ar_budget']
            items.append(f'The acquired-rights budget changed: {a["default_B_AR_kt_2026_2050"]:,.0f} → '
                         f'{a["B_AR_kt_2026_2050"]:,.0f} kt CO2e (2026–2050), because '
                         f'{", ".join(a["reasons"])} changed the history it is built from.')
        for o in f['outside_paper_range']:
            items.append(f'{o["option"]} = {o["value"]} is outside the range the paper tested ({o["tested"]}).')
        if not f['mc_band_available']:
            items.append('No Monte Carlo uncertainty band for this run: bands exist for the Reference, the Moderate '
                         'and Ambitious Pathways and TL, with every other option at its default.')
        if f['miletus_option_used']:
            items.append('Miletus option used (not in the paper): ' + '; '.join(f['miletus_options']) + '.')
        if not items:
            return ui.div('This run is one the paper reports; its numbers are the paper’s.',
                          class_='alert alert-success')
        return ui.div(ui.strong('Notes on this run'), ui.tags.ul(*[ui.tags.li(x, class_='flag') for x in items]),
                      class_='alert alert-warning')

    @render.ui
    def headline():
        res = need()
        if res is None:
            return None
        r, m = res['r'], res['r'].metrics

        def box(name, extra=''):
            return ui.value_box(S.label(name), f'{fmt(name, m[name])}', ui.p(f'{S.unit(name)} {extra}'.strip()))

        band = r.mc_band or {}

        def mc(name):
            q = band.get(name)
            if not q:
                return ''
            s = f'(90 %: {fmt(name, q["p5"])}–{fmt(name, q["p95"])}'
            if q.get('probability_LoE_at_most_1') is not None:
                s += f'; within budget in {100 * q["probability_LoE_at_most_1"]:.0f} % of draws'
            return s + ')'

        return ui.layout_columns(
            box('carbon_kt', mc('carbon_kt')), box('LoE_AR', mc('LoE_AR')), box('LoE_AtP', mc('LoE_AtP')),
            ui.value_box('Committed after 2050',
                         f'{m["committed_lower_kt"]:,.0f}–{m["committed_upper_kt"]:,.0f}',
                         ui.p('kt CO2e, range (not in the total)')),
            box('floor_area_Mm2'), col_widths=(3, 2, 2, 3, 2))

    @render.ui
    def fig_annual():
        res = need()
        return None if res is None else fig_html(CH.annual_carbon(res['r']))

    @render.ui
    def fig_cumulative():
        res = need()
        return None if res is None else fig_html(CH.cumulative(res['r']))

    @render.ui
    def fig_bands_floor():
        res = need()
        return None if res is None else fig_html(CH.bands(display_bands(res['r'].bands), 'floor'))

    @render.ui
    def fig_bands_carbon():
        res = need()
        return None if res is None else fig_html(CH.bands(display_bands(res['r'].bands), 'carbon'))

    @render.ui
    def contrib():
        res = need()
        if res is None:
            return None
        if res['single'] is None:
            return help_('No lever is on: there is nothing to attribute.')
        return ui.layout_columns(ui.div(fig_html(CH.single_lever(res['single']))),
                                 ui.div(fig_html(CH.waterfall(res['wf']))), col_widths=(5, 7))

    @render.ui
    def shapley_btn():
        res = need()
        if res is None or res['single'] is None or res['shap_pre'] is not None:
            return None
        return ui.input_action_button('shapley_go', 'Compute the exact Shapley split',
                                      class_='btn-outline-dark btn-sm me-2')

    @render.text
    def shapley_note():
        res = need()
        if res is None or res['single'] is None:
            return ''
        if res['shap_pre'] is not None:
            return ('Exact Shapley split, precomputed for this run (identical to the paper\'s shapley.csv). '
                    'Order-free; the step-by-step chart depends on order.')
        n = C.shapley_run_count(res['cfg'])
        return f'{n:,} runs, about {max(1, round(n * 0.022))} s. Order-free; the step-by-step chart depends on order.'

    @reactive.effect
    @reactive.event(input.shapley_go)
    def _shapley():
        res = need()
        if res is None or res['single'] is None:
            return
        with ui.Progress() as p:
            p.set(message='Computing the exact Shapley split…')
            t = time.perf_counter()
            shap.set((C.shapley(res['cfg']), time.perf_counter() - t))

    @render.ui
    def shapley_out():
        s = shap()
        res = need()
        if s is None and res is not None and res.get('shap_pre') is not None:
            s = (res['shap_pre'], None)
        if s is None:
            return None
        df, secs = s
        d = df[df['metric'] == 'carbon_kt']
        rows = [ui.tags.tr(ui.tags.th('Lever'), ui.tags.th('Carbon saved (kt)'), ui.tags.th('Share'))]
        rows += [ui.tags.tr(ui.tags.td(f'{x.player} {x.name}'), ui.tags.td(f'{x.reduction:,.0f}'),
                            ui.tags.td(f'{100 * x.share_of_total:.1f} %')) for x in d.itertuples()]
        return ui.div(fig_html(CH.shapley(df)), ui.tags.table(*rows, class_='table table-sm w-auto'),
                      help_('Precomputed offline.' if secs is None else f'Computed in {secs:.1f} s.'))

    @render.ui
    def table():
        res = need()
        if res is None:
            return None
        m = res['r'].metrics
        rows = [ui.tags.tr(ui.tags.th('Result'), ui.tags.th('Value'), ui.tags.th('Unit'))]
        for k, v in m.items():
            if S.shown(k) and k not in ('run', 'scenario'):
                rows.append(ui.tags.tr(ui.tags.td(S.label(k), title=S.help_text(k)), ui.tags.td(fmt(k, v)),
                                       ui.tags.td('' if S.unit(k) == 'text' else S.unit(k))))
        return ui.div(ui.tags.table(*rows, class_='table table-sm table-hover w-auto'),
                      help_('Hover a result for its meaning. The paper diagnostics and the re-occupation mechanics '
                            'are in the CSV download.'))

    # ---- downloads ----
    def _r():
        res = need()
        if res is None:
            raise ValueError('No result to download.')
        return res['r']

    @render.download_button(filename=lambda: f'miletus_{_r().run_label.replace(":", "").replace(" ", "_")}_results.csv')
    def dl_results():
        yield REC.results_csv(_r())

    @render.download_button(filename=lambda: f'miletus_{_r().run_label.replace(":", "").replace(" ", "_")}_annual.csv')
    def dl_annual():
        yield REC.annual_csv(_r())

    @render.download_button(filename=lambda: f'miletus_{_r().run_label.replace(":", "").replace(" ", "_")}_bands.csv')
    def dl_bands():
        yield REC.bands_csv(_r())

    @render.download_button(filename=lambda: f'miletus_{_r().run_label.replace(":", "").replace(" ", "_")}_record.json')
    def dl_record():
        yield REC.run_record_json(_r())


app = App(app_ui, server, static_assets={'/plotly': PLOTLY_JS})
