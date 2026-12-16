"""Miletus app (Shiny for Python). The app calls run(config) and the result helpers of the miletus package only;
labels and help text come from docs/RESULTS_SCHEMA.md, the RunConfig field descriptions and the paper's Table 1.
No model logic here.

Start:  python -m shiny run app/app.py --port 8000
"""
from __future__ import annotations

import asyncio
import functools
import hashlib
import os
import re
import sys
import threading
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(APP_DIR)
for p in (APP_DIR, REPO):
    if p not in sys.path:
        sys.path.insert(0, p)

import plotly                                                   # noqa: E402
from ruamel.yaml import YAML                                     # noqa: E402
from pydantic import ValidationError                            # noqa: E402
from shiny import App, reactive, render, ui                     # noqa: E402

import charts as CH                                             # noqa: E402
import content as T                                             # noqa: E402
from schema import tnum                                         # noqa: E402
import mapping as M                                             # noqa: E402
import schema as S                                              # noqa: E402
from miletus import contributions as C                         # noqa: E402
from miletus import levers_native as LN                         # noqa: E402
from miletus import mc as MC                                    # noqa: E402
from miletus import menu_ext as MX                              # noqa: E402
from miletus import mc_job as MCJOB                             # noqa: E402
from miletus import mc_queue as MCQ                             # noqa: E402
from miletus import record as REC                               # noqa: E402
from miletus import budget_file as BFILE                        # noqa: E402
from miletus import share as SH                                 # noqa: E402
from miletus import window as W                                 # noqa: E402
from miletus import decomposition as DEC                         # noqa: E402
from miletus import more_results as MR                          # noqa: E402
from miletus import __version__ as MILETUS_VERSION              # noqa: E402
from miletus import views as V                                  # noqa: E402
from miletus.config import (ABSORPTION_END_MAX, ABSORPTION_END_MIN, BLEND_LEVERS, COMPLETION_LAG_MAX, COMPLETION_LAG_MIN, COMPLETION_RATE_MAX, COMPLETION_RATE_MIN,  # noqa: E402
                            CONST_RATE_MAX_PCT, CONST_RATE_MIN_PCT, LEVERS, MULTIPLIER_MAX, MULTIPLIER_MIN,
                            RAMP_END_MAX, RAMP_END_MIN, STAGES, TYPOLOGIES, RunConfig)
from miletus.run import run                                     # noqa: E402

import levers as LV                                             # noqa: E402  (paper core: lever and strategy names)

PLOTLY_JS = os.path.join(os.path.dirname(plotly.__file__), 'package_data')
DEF = M.defaults()
DESC = {k: (f.description or '') for k, f in RunConfig.model_fields.items()}
STRATEGY_LABEL = {'S1': 'Avoid (L1–L5)', 'S2': 'Switch (L6–L8)', 'S3': 'Improve (L9, L10)'}
LEVEL_NAMES = {'reference': 'Reference', 'moderate': 'Moderate', 'ambitious': 'Ambitious', 'tl': 'TL'}
MAX_SAVED = 4
BAND_SOURCE_TEXT = {
    'paper': 'Uncertainty: the published Monte Carlo.',
    'miletus_precomputed': 'Uncertainty: computed with the published method (precomputed).',
    'on_demand': 'Uncertainty: computed with the published method (in this session).',
}
PLAY_ICON = ui.HTML('<svg class="icon-play" width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" '
                    'focusable="false"><path d="M2 1.2v9.6L10.4 6z" fill="currentColor"/></svg>')
def asset(path):
    """A file of app/www with ?v=<the start of its SHA-256>: a browser loads the new file after an update."""
    full = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)
    with open(full, 'rb') as f:
        return f'{path}?v={hashlib.sha256(f.read()).hexdigest()[:10]}'


READY = {   # the published scenarios of the Model page: button id -> scenario key (content.SCENARIOS)
    'p_ref': 'reference', 'p_mod': 'moderate', 'p_amb': 'ambitious', 'p_tl': 'tl'}
ALL_LEVERS = {'all_reference': 'reference', 'all_moderate': 'moderate', 'all_ambitious': 'ambitious', 'all_tl': 'tl'}

# ---- full Monte Carlo on demand: one job at a time in this server process; others wait their turn ----
# MILETUS_ONDEMAND_MC=off (a host with too little memory: the worker needs about 2.5 GB) does not offer the full
# Monte Carlo; the page says so. The precomputed bands are shown either way.
# Anonymous visit counts (GoatCounter: no cookies, no personal data; About, Privacy). MILETUS_ANALYTICS=off turns it off.
ANALYTICS = os.environ.get('MILETUS_ANALYTICS', 'on').strip().lower() not in ('off', '0', 'false', 'no')
GC_ENDPOINT = 'https://gerasimos.goatcounter.com/count'
GC_SCRIPT = '//gc.zgo.at/count.js'
# Pause after this many minutes without input (closes the session, so an idle page keeps no server awake); 0: never.
IDLE_MINUTES = float(os.environ.get('MILETUS_IDLE_MINUTES', '3'))
# Reference values in More results (packs/nz/reference_values.csv): hidden until their primary sources are verified;
# MILETUS_REFERENCE_VALUES=on shows them (CHANGELOG backlog).
REFERENCE_VALUES = MR.reference_values_shown()
REFERENCE_CAVEAT = ('Indicative only. Miletus counts the building items covered by its case-study LCAs and reports per '
                    'm² of gross floor area; LETI targets use gross internal area and include fittings and services. '
                    'Lower values here mainly reflect narrower scope, not better performance.')
ONDEMAND_MC = os.environ.get('MILETUS_ONDEMAND_MC', 'on').strip().lower() not in ('off', '0', 'false', 'no')
# Hosted (MILETUS_ONDEMAND_MC=off): no button and no queue; where no precomputed band exists, this note.
# Approximate bands (scaled from the nearest computed band, D35) did not pass their validation
# (precomputed/nz/validation/VALIDATION.md), so none is shown (D35; About and README say which runs carry a band).
ONDEMAND_OFF_TEXT = 'No uncertainty band for this combination.'
# A result the stored data give for 2026-2050 only, with a shorter reporting window (D41)
WINDOW_ONLY_TEXT = 'Available for 2026–2050 only.'
MC_SESSION = {}         # session id -> dict(ticket, phase 'waiting' | 'running', progress (done, total)), this process
MC_CANCEL = set()       # session ids whose uncertainty run is to stop: Cancel pressed, or the page closed or reloaded


MCCancelled = MCJOB.Cancelled


def _mc_job(settings, sid):
    """One full Monte Carlo for one session, in a worker process (miletus/mc_job.py: its memory, about 2.3 GB at the
    peak, goes back to the system when it ends), when its turn comes: one at a time on the host, across all sessions
    and app processes (miletus/mc_queue.py). Stops once the session asks (MC_CANCEL: Cancel, or the page closed or
    reloaded), whether waiting or running, so the next in line starts."""
    cancel = lambda: sid in MC_CANCEL
    ticket = MCQ.join()
    MC_SESSION[sid] = dict(ticket=ticket, phase='waiting', progress=(0, 0))
    try:
        with MCQ.Slot(ticket, cancel, MC.estimated_seconds()) as slot:
            MC_SESSION[sid].update(phase='running')

            def prog(j, n):
                MC_SESSION[sid]['progress'] = (j, n)
                slot.progress(j, n)
            return MCJOB.run(settings, progress=prog, cancelled=cancel)
    except MCQ.Cancelled:
        raise MCCancelled from None
    finally:
        MC_SESSION.pop(sid, None)
        MC_CANCEL.discard(sid)


def select_band(r, cfg, od=None):
    """(summary band for the run's reporting window and budget, annual band, source) or (None, annual band or None,
    'none' | 'precomputed_2050_only'). od: the on-demand Monte Carlo result of the run's draws (mc.draws_key), if any.
    Precomputed bands cover 2026-2050 only (AR and AtP); the on-demand Monte Carlo gives every window and your budget
    (window totals per draw, mc.window_band), drawn exactly as a precomputed band."""
    end = cfg.window_end
    if r.uncertainty is not None and end == 2050 and cfg.budget != 'user':
        return r.uncertainty, r.uncertainty_annual, r.mc_band_source
    if od is not None:
        band = MC.window_band(od['windows'], end, W.user_budget_window(cfg, end))
        return band, od['annual'].drop(columns='run'), 'on_demand'
    if r.uncertainty is not None:
        return (r.uncertainty if end == 2050 else None), r.uncertainty_annual, 'precomputed_2050_only'
    return None, None, 'none'


def unique_name(name, taken):
    """name, or 'name (k)' with the smallest k >= 2 not taken (at most 40 characters, as a saved run's name)."""
    if name not in taken:
        return name
    k = 2
    while True:
        tail = f' ({k})'
        cand = name[:40 - len(tail)] + tail
        if cand not in taken:
            return cand
        k += 1


def display_name(r, number=None):
    """'Reference', 'Moderate Pathway', 'Ambitious Pathway' or 'Theoretical Limit' when every setting equals that
    published scenario (content.scenario_name; the reporting window does not count), else 'Custom run N'."""
    name = T.scenario_name(r.config)
    if name is not None:
        return name
    return f'Custom run {number}' if number else 'Custom run'


@functools.lru_cache(maxsize=1)
def reference_and_tl():
    return run(RunConfig()), run(RunConfig(levers={L: 'tl' for L in LEVERS}))


# ================================================================ helpers ====
def help_(text):
    return ui.p(text, class_='text-muted small mb-2')


PLOT_CONFIG = dict(displaylogo=False, toImageButtonOptions=dict(format='png', scale=2, filename='miletus_chart'))


def fig_html(fig):
    return ui.HTML(fig.to_html(full_html=False, include_plotlyjs=False, config=PLOT_CONFIG))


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
        return f'{tnum(v)}'
    return f'{tnum(v, 2)}'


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


def _typ(d, f):
    return ', '.join(f'{t} {f(x)}' for t, x in d.items())


def level_value(L, level):
    """The value a lever level gives, in words and native units (levers_native; display only)."""
    if L in LN.ONE_NUMBER:
        info = LN.ONE_NUMBER[L]
        v = LN.native_value(L, level) * info['display_scale']
        return f'{v:.3g} {info["unit"]}'
    v = LN.native_display(L, level)['values']
    if L == 'L1':
        return f'household size {v[2050]:.2f} people in 2050'
    if L == 'L4':
        return 'extra-space margin removed: ' + _typ(v, lambda x: f'{100 * x:.0f} %')
    if L == 'L5':
        return 'design floor area per occupant ×' + (f'{list(v.values())[0]:.2f}' if len(set(v.values())) == 1
                                                     else _typ(v, lambda x: f'{x:.2f}'))
    if L == 'L8':
        return 'material carbon (A1–A3) per m² in 2035 ×' + _typ(v, lambda x: f'{x[2035]:.2f}')
    if L == 'L9':
        return f'construction carbon (A4–A5) per m² ×{v[2035]:.2f} of 2025 in 2035, ×{v[2050]:.2f} in 2050'
    if L == 'L10':
        return 'production carbon (A1–A3) in 2050 ×' + _typ(v, lambda x: f'{x[2050]:.2f}') + ' of the average path'
    return native_text(L, level)


# ================================================================ UI ====
def lever_row(L):
    rows, _ = T.lever_table()
    info = rows[L]
    if L in BLEND_LEVERS:
        custom = [ui.input_slider(f'cs_{L}', 'Custom: from the Reference (0 %) to the Theoretical Limit (100 %)',
                                  0, 100, DEF[f'cs_{L}'], step=1, post=' %', width='100%')]
    else:
        custom = [ui.input_slider(f'lam_{L}', 'Custom: from the Reference (0) to Ambitious (1)', 0, 1,
                                  DEF[f'lam_{L}'], step=0.01, width='100%')]
    if L in LN.ONE_NUMBER:
        one = LN.ONE_NUMBER[L]
        custom.append(ui.div(
            ui.input_numeric(f'nat_{L}', f'or enter the {one["parameter"]} ({one["unit"]})', None, step=0.01),
            ui.output_ui(f'natinfo_{L}'), class_='mb-2'))
    custom.append(ui.output_ui(f'natv_{L}'))
    levels = ui.tags.table(
        *[ui.tags.tr(ui.tags.td(ui.strong(LEVEL_NAMES[lv]), class_='pe-3 text-nowrap'),
                     ui.tags.td(level_value(L, lv), class_='pe-3'),
                     ui.tags.td(T.level_meaning(L, lv), class_='text-muted'))
          for lv in ('reference', 'moderate', 'ambitious', 'tl')],
        class_='table table-sm small mb-1 lever-levels')
    tip = f'{info["what"]} ({info["strategy"]})'
    return ui.card(
        ui.card_header(ui.span(f'{L} {LV.LEVER_NAMES[L]}'), ' ',
                       ui.tooltip(ui.span('ⓘ', class_='run-info', tabindex='0',
                                          **{'aria-label': f'What {L} changes'}), tip, placement='right')),
        ui.input_radio_buttons(f'lv_{L}', None, M.LEVEL_CHOICES, selected=DEF[f'lv_{L}'], inline=True),
        levels,
        ui.panel_conditional(f"input.lv_{L} === 'custom'", *custom),
        class_='mb-2')


STRATEGY_CLASS = {'S1': 'avoid', 'S2': 'switch', 'S3': 'improve'}


def lever_groups():
    """The lever cards in their strategy groups: tinted by the published strategy colour, each group named (D37)."""
    return [ui.div(ui.div(STRATEGY_LABEL[S], class_='strategy-label', role='heading', **{'aria-level': '3'}),
                   *[lever_row(L) for L in LV.STRATEGIES[S]], class_=f'strategy-group strategy-{STRATEGY_CLASS[S]}')
            for S in ('S1', 'S2', 'S3')]


def mult_grid():
    rows = [ui.tags.tr(ui.tags.th(''), *[ui.tags.th(s) for s in STAGES])]
    for t in TYPOLOGIES:
        rows.append(ui.tags.tr(ui.tags.td(t), *[
            ui.tags.td(ui.input_numeric(M.mult_id(t, s), None, DEF[M.mult_id(t, s)], min=MULTIPLIER_MIN,
                                        max=MULTIPLIER_MAX, step=0.05, width='110px')) for s in STAGES]))
    return ui.tags.table(*rows, class_='table table-sm w-auto')


def preset_bar():
    return ui.card(
        ui.card_header('Published scenarios'),
        help_(T.SCENARIOS_HELP),
        ui.div(*[ui.input_action_button(k, T.SCENARIOS[key][0], class_='btn-scenario me-1 mb-1 run-control')
                 for k, key in READY.items()]))


def all_levers_bar():
    return ui.div(ui.span('Set all levers to: ', class_='fw-semibold me-2'),
                  *[ui.input_action_button(k, LEVEL_NAMES[lv], class_='btn-sm btn-outline-secondary me-1 run-control')
                    for k, lv in ALL_LEVERS.items()],
                  help_('Sets the ten levers only; press Run to apply.'),
                  class_='mb-3')


run_bar = ui.div(                       # the Model page only (sticky there)
    ui.div(ui.input_action_button('run', ui.span(PLAY_ICON, 'Run'), class_='btn-primary me-3 run-control btn-run'),
           ui.output_ui('run_status', inline=True),
           class_='d-flex align-items-center flex-wrap gap-1'),
    class_='run-bar')

# Tab icons: inline SVGs, no icon library. One style: 2 px strokes in the tab label's colour (currentColor: light grey,
# off-white when active or hovered, on the dark navbar) with round caps and joins, and one fill each in the frame's
# line grey (app/_brand.yml frame-line). No data colour: the active tab is marked by its red underline (D38).
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '_brand.yml'), encoding='utf-8') as _f:
    _PAL = YAML(typ='safe').load(_f)['color']['palette']
ICON_INK, ICON_FILL = 'currentColor', _PAL['frame-line']
_ICON_PATHS = {
    'Getting Started': '<path d="M4.5 4v12l8.5-6z"/><circle cx="16.5" cy="10" r="1.9" fill="{b}" stroke="none"/>',
    'Model': '<path d="M10 2.5l6.5 3.75v7.5L10 17.5l-6.5-3.75v-7.5z"/><path d="M3.5 6.25L10 10l6.5-3.75M10 10v7.5"/>'
             '<circle cx="10" cy="6.2" r="1.6" fill="{b}" stroke="none"/>',
    'Results': '<path d="M2.5 17h15"/><rect x="3.5" y="10" width="3" height="4.5" rx="0.5"/>'
               '<rect x="8.5" y="3" width="3" height="11.5" rx="0.5" fill="{b}"/>'
               '<rect x="13.5" y="7" width="3" height="7.5" rx="0.5"/>',
    'Compare': '<rect x="2.5" y="4" width="6.5" height="12" rx="1.5"/>'
               '<rect x="11" y="4" width="6.5" height="12" rx="1.5" fill="{b}"/>',
    'Glossary': '<path d="M10 5.5C8.5 4 6 3.5 3 4v11c3-.5 5.5 0 7 1.5 1.5-1.5 4-2 7-1.5V4c-3-.5-5.5 0-7 1.5z"/>'
                '<path d="M10 5.5v11"/><path d="M12.5 3.3h3v6.4L14 8.5l-1.5 1.2z" fill="{b}" stroke="none"/>',
    'About': '<circle cx="10" cy="10" r="7.5"/><path d="M10 9.2v5"/>'
             '<circle cx="10" cy="6.2" r="1.4" fill="{b}" stroke="none"/>',
}


def panel(title, *content):
    """A page of the navbar: its tab shows the title after its icon; the tab's value is the title."""
    svg = (f'<svg class="tab-icon" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="{ICON_INK}" '
           'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
           + _ICON_PATHS[title].replace('{b}', ICON_FILL) + '</svg>')
    return ui.nav_panel(title, *content, icon=ui.HTML(svg))


page_start = panel(
    'Getting Started',
    ui.div(
        ui.h2(T.START_TITLE, class_='start-title mt-3'),
        ui.p(T.START_TEXT, class_='text-block'),
        ui.h4('Steps', class_='mt-4'),
        ui.tags.ol(*[ui.tags.li(ui.strong(head + ' '), text) for head, text in T.START_STEPS], class_='text-block'),
        ui.h4('Model structure', class_='mt-4'),
        ui.HTML(T.model_svg()),
        class_='container', style='max-width: 1450px'))

page_model = panel(
    'Model',
    run_bar,
    ui.div(
        preset_bar(),
        ui.accordion(
            ui.accordion_panel('Policy Intervention Levers', all_levers_bar(), help_(T.LEVERS_HELP), *lever_groups()),
            ui.accordion_panel(
                'Adoption',
                ui.input_radio_buttons('ramp_choice', 'Levers reach full strength', M.RAMP_CHOICES,
                                       selected=DEF['ramp_choice']),
                ui.panel_conditional("input.ramp_choice === 'year'",
                                     ui.input_numeric('ramp_year', 'Year', DEF['ramp_year'], min=RAMP_END_MIN,
                                                      max=RAMP_END_MAX, step=1)),
                help_(T.MODEL_HELP['ramp'])),
            ui.accordion_panel(
                'Replacement',
                ui.input_radio_buttons('replacement', 'Net replacement of existing dwellings',
                                       M.REPLACEMENT_CHOICES, selected=DEF['replacement']),
                ui.panel_conditional("input.replacement === 'CONST'",
                                     ui.input_text('const_rate', f'Constant rate, % of the stock per year '
                                                   f'({CONST_RATE_MIN_PCT:g}–{CONST_RATE_MAX_PCT:g})',
                                                   DEF['const_rate'])),
                help_(T.MODEL_HELP['replacement']), help_(T.MODEL_HELP['constant_rate_pct'])),
            ui.accordion_panel(
                'Overbuild absorption',
                ui.input_radio_buttons('absorb_choice', 'The 2026 overbuild surplus is taken up',
                                       M.ABSORPTION_CHOICES, selected=DEF['absorb_choice']),
                ui.panel_conditional("input.absorb_choice === 'year'",
                                     ui.input_numeric('absorb_year', 'Year', DEF['absorb_year'],
                                                      min=ABSORPTION_END_MIN, max=ABSORPTION_END_MAX, step=1)),
                help_(T.MODEL_HELP['overbuild_absorption']), help_(T.ABSORPTION_HELP)),
            ui.accordion_panel(
                'Completion rate and consent lag',
                ui.input_numeric('completion_rate', 'Completion rate (share of consented floor area built)',
                                 DEF['completion_rate'], min=COMPLETION_RATE_MIN, max=COMPLETION_RATE_MAX,
                                 step=0.005),
                ui.input_numeric('completion_lag_months', 'Months from consent to completion',
                                 DEF['completion_lag_months'], min=COMPLETION_LAG_MIN, max=COMPLETION_LAG_MAX,
                                 step=1),
                help_(T.MODEL_HELP['completion'])),
            ui.accordion_panel(
                'Carbon',
                ui.input_switch('decarbonisation', 'Decarbonisation of materials and construction',
                                DEF['decarbonisation']),
                help_(T.MODEL_HELP['decarbonisation']),
                ui.h6('Carbon-factor multipliers (1 = default)'), mult_grid(), help_(T.MODEL_HELP['factor_multipliers'])),
            ui.accordion_panel(
                'Budget and reporting window',
                ui.input_radio_buttons('window_end', 'Reporting window', M.WINDOW_CHOICES, selected=DEF['window_end'],
                                       inline=True),
                help_(T.MODEL_HELP['window_end']),
                ui.input_radio_buttons('budget', 'Carbon budget to compare against', M.BUDGET_CHOICES,
                                       selected=DEF['budget']),
                help_(T.MODEL_HELP['budget']),
                ui.panel_conditional(
                    "input.budget === 'user'",
                    ui.input_radio_buttons('user_mode', None, M.USER_MODE_CHOICES, selected=DEF['user_mode'],
                                           inline=True),
                    ui.panel_conditional("input.user_mode === 'total'",
                                         ui.input_numeric('user_total', 'User-defined budget, total 2026–2050 (kt CO2e)',
                                                          DEF['user_total'], min=0)),
                    ui.panel_conditional("input.user_mode === 'file'",
                                         ui.input_file('user_file', 'User-defined budget by year (CSV or Excel)',
                                                       accept=['.csv', '.xlsx'], multiple=False),
                                         ui.download_button('dl_template', 'Template (CSV)', class_='btn-sm mb-2'),
                                         ui.output_ui('user_file_status')),
                    help_(T.USER_BUDGET_HELP))),
            open=False, multiple=True),         # closed when the page opens: users open the levers themselves
        class_='mt-3'))

page_results = panel(
    'Results',
    ui.div(
        ui.output_ui('stale_note'),
        ui.div(ui.div(ui.output_ui('verdict_ui'), class_='flex-grow-1'),      # the run summary bar: full width
               ui.div(ui.input_action_button('share_btn', 'Share link', class_='btn-sm btn-outline-secondary me-1'),
                      ui.input_action_button('save_btn', 'Save this run', class_='btn-sm btn-outline-secondary'),
                      class_='text-nowrap'),
               class_='verdict-card d-flex flex-wrap align-items-start gap-2'),
        ui.output_ui('run_error'),
        ui.output_ui('headline'),
        ui.layout_columns(
            ui.card(ui.div(ui.input_radio_buttons('annual_budget', None, {'AR': 'Budget: acquired rights (AR)',
                                                                         'AtP': 'Budget: ability to pay (AtP)'},
                                                  selected='AR', inline=True), class_='small'),
                    ui.output_ui('fig_annual', class_='chart-output')),
            ui.card(ui.output_ui('fig_cumulative', class_='chart-output')), col_widths=(7, 5)),
        ui.card(ui.card_header(ui.div('Floor area and carbon intensity'),
                               ui.div('Cumulative over the reporting window', class_='card-subtitle-line')),
                ui.layout_columns(ui.div(ui.output_ui('fig_sits', class_='chart-output'),
                                         help_(CH.SITS_CAPTION + ' ' + T.SITS_NOTE)),
                                  ui.div(ui.output_ui('fig_lmdi', class_='chart-output'), help_(CH.LMDI_CAPTION)),
                                  col_widths={'sm': (12, 12), 'lg': (6, 6)})),
        ui.card(ui.card_header('Uncertainty'), ui.output_ui('uncertainty')),
        ui.card(ui.card_header('Demand bands'),
                ui.input_radio_buttons('bands_what', None, {'floor': 'Floor area', 'carbon': 'Carbon'},
                                       selected='floor', inline=True),
                ui.layout_columns(ui.output_ui('fig_bands', class_='chart-output'), ui.output_ui('fig_shares', class_='chart-output'), col_widths=(7, 5))),
        ui.card(ui.card_header('Carbon by life-cycle stage and by material'),
                ui.layout_columns(ui.output_ui('fig_stages', class_='chart-output'), ui.output_ui('fig_materials', class_='chart-output'), col_widths=(6, 6))),
        ui.card(ui.card_header('Lever contributions'),
                ui.output_ui('contrib', class_='chart-output'),
                ui.div(ui.output_ui('shapley_btn', inline=True), ui.output_text('shapley_note', inline=True),
                       class_='my-2'),
                ui.output_ui('shapley_out', class_='chart-output')),
        ui.card(ui.card_header('Downloads'),
                ui.div(ui.download_button('dl_results', 'Results (all fields, CSV)', class_='me-2 mb-1'),
                       ui.download_button('dl_annual', 'By year (CSV)', class_='me-2 mb-1'),
                       ui.download_button('dl_bands', 'Demand bands by year (CSV)', class_='me-2 mb-1'),
                       ui.download_button('dl_record', 'Run record (JSON)', class_='me-2 mb-1')),
                help_('The run record holds what is needed to repeat the run; each chart’s camera button saves it '
                      'as PNG.')),
        ui.card(ui.card_header('All results'), ui.output_ui('table')),
        ui.card(ui.card_header('Settings of this run'), ui.output_ui('run_status_chip'), ui.output_ui('settings_all')),
        ui.accordion(ui.accordion_panel('More results', ui.output_ui('more_results'), value='more'),
                     id='more_acc', open=False, class_='mb-3'),
        class_='mt-3'))

page_compare = panel(
    'Compare',
    ui.div(ui.output_ui('compare', class_='chart-output'),
           ui.panel_conditional(
               "input.cmp_pick", ui.card(
                   ui.card_header('Saved runs'),
                   ui.div(ui.input_select('cmp_pick', 'Saved run', choices=[], width='260px'),
                          ui.input_text('cmp_name', 'New name', width='260px'),
                          ui.div(ui.input_action_button('cmp_rename', 'Rename', class_='btn-sm btn-outline-secondary me-1'),
                                 ui.input_action_button('cmp_remove', 'Remove', class_='btn-sm btn-outline-secondary me-1'),
                                 ui.input_action_button('compare_clear', 'Remove all',
                                                        class_='btn-sm btn-outline-secondary'),
                                 class_='mb-3'),
                          class_='d-flex flex-wrap align-items-end gap-3'))),
           class_='mt-3'))

page_glossary = panel(
    'Glossary',
    ui.div(ui.h2('Glossary', class_='page-title mt-3'),
           *[ui.TagList(ui.h3(section, class_='mt-4'),
                        ui.tags.dl(*[x for term, text in entries
                                     for x in (ui.tags.dt(term), ui.tags.dd(text, class_='mb-3'))]))
             for section, entries in T.GLOSSARY_SECTIONS],
           class_='container', style='max-width: 900px'))

_M = REC.PAPER


def cite_item(text):
    """One How-to-cite item, its web address as a link."""
    m = re.search(r'https://\S+', text)
    if m is None:
        return ui.tags.li(text)
    return ui.tags.li(text[:m.start()], ui.a(m.group(0), href=m.group(0), target='_blank', rel='noopener'),
                      text[m.end():])


FOOTER = ui.tags.footer(
    ui.span(T.edition_title()), ' · ', ui.span(f'model version {_M["version"]}'), ' · ',
    ui.a('Citation', href='#how-to-cite', class_='go-cite'), class_='app-footer')

page_about = panel(
    'About',
    ui.div(
        ui.img(src=asset('www/miletus-logo.svg'), alt='Miletus', class_='about-logo'),
        ui.p(T.ABOUT_WHAT),
        ui.h5('Underlying analysis'),
        ui.p(T.BASED_ON[0].upper() + T.BASED_ON[1:]),
        ui.h5('Method'),
        *[ui.p(ui.strong(h + '. '), t) for h, t in T.HOW_IT_WORKS],
        ui.p(ui.a(T.PAPER_LINK[0], href=T.PAPER_LINK[1], target='_blank', rel='noopener')),
        ui.h5('Version history'),
        ui.tags.ul(*[ui.tags.li(ui.strong(vs[0] if len(vs) == 1 else f'{vs[0]}–{vs[-1]}'), ': ', text)
                     for vs, text in T.WHATS_NEW], class_='whats-new'),
        ui.p('Full change log: ', ui.a('CHANGELOG.md in the repository', href=T.CHANGELOG_URL, target='_blank',
                                       rel='noopener'), '.'),
        ui.h5('Feedback'),
        ui.p(ui.a(T.FEEDBACK[0], href=T.FEEDBACK[1], target='_blank', rel='noopener')),
        ui.h5('Privacy'),
        ui.p(T.PRIVACY),
        ui.h5('Links'),
        ui.tags.ul(*[ui.tags.li(ui.a(lab, href=url, target='_blank', rel='noopener') if url else lab)
                     for lab, url in T.ABOUT_LINKS]),
        ui.h5('References'),
        ui.tags.ol(*[ui.tags.li(ui.markdown(e)) for _, e in T.reference_entries()], class_='references'),
        help_(T.REFERENCES_NOTE),
        ui.p(ui.strong('Method reference. '), *T.METHOD_REFERENCES),
        ui.h5('Citation', id='how-to-cite'),
        ui.tags.ul(*[cite_item(c) for c in T.HOW_TO_CITE]),
        ui.h5('Licence'),
        ui.p(T.LICENCE),
        ui.h5('Acknowledgements'),
        ui.p(T.ACKNOWLEDGEMENTS),
        ui.h5('Model and data version'),
        ui.output_ui('versions'),
        class_='container text-block'))

# The look is app/_brand.yml (brand.yml: colours, font, sizes and style rules); the logo and favicon are its files.
APP_DIR = os.path.dirname(os.path.abspath(__file__))
BRAND = os.path.join(APP_DIR, '_brand.yml')
THEME = ui.Theme.from_brand(BRAND)
with open(BRAND, 'rb') as _f:                 # the theme's CSS path carries a hash of _brand.yml: a browser loads the
    THEME.name = f'Miletus-{hashlib.sha256(_f.read()).hexdigest()[:10]}'     # new styling after an update
_logo = THEME.brand.logo.images                             # paths relative to _brand.yml, served from app/www
LOGO, LOGO_ON_DARK, FAVICON = (str(_logo[k].path.root.as_posix()) for k in ('wordmark', 'wordmark-on-dark', 'icon'))

JS = """
Shiny.addCustomMessageHandler('invalid', function(m) {
  $('#' + m.id).toggleClass('is-invalid', !!m.on);
});
// the loading screen: shown from the first paint until the app has drawn its first outputs and its fonts have loaded
// (so the page never shows in a fallback font; the font wait is capped at 3 s, the whole screen at 30 s)
(function() {
  let done = false;
  function hide() { if (done) return; done = true; const el = document.getElementById('app-loading');
                    if (el) { el.classList.add('loaded'); setTimeout(function() { el.remove(); }, 400); } }
  $(document).one('shiny:idle', function() {
    const fonts = (document.fonts && document.fonts.ready) ? document.fonts.ready : Promise.resolve();
    Promise.race([fonts, new Promise(function(r) { setTimeout(r, 3000); })]).then(function() { setTimeout(hide, 150); });
  });
  setTimeout(hide, 30000);
})();
// A tooltip inside an output that is about to be redrawn, or on a page being left, is closed at once: an open one is
// hidden without its fade, and a fade still running (open or close) is ended now, by the transitionend event Bootstrap
// waits for. Otherwise Bootstrap's end-of-fade callback runs after bslib has disposed of the tooltip (the redraw
// removes it) and throws "Cannot convert undefined or null to object" (Bootstrap 5.3.8, Tooltip._isWithActiveTrigger).
function closeTooltipsIn(root) {
  if (!root || !window.bootstrap || !bootstrap.Tooltip) return;
  root.querySelectorAll('*').forEach(function(el) {
    const tt = bootstrap.Tooltip.getInstance(el);
    if (!tt || !tt.tip) return;
    tt.tip.classList.remove('fade');
    tt.tip.dispatchEvent(new Event('transitionend'));     // ends a fade in progress: its callback runs now
    tt.hide();                                            // an open tooltip closes at once (no fade left)
    tt.tip && tt.tip.dispatchEvent(new Event('transitionend'));
  });
}
$(document).on('shiny:value', function(e) { closeTooltipsIn(document.getElementById(e.name)); });
$(document).on('hide.bs.tab', '.navbar a[data-bs-toggle="tab"]', function(e) {
  const pane = document.querySelector(e.target.getAttribute('data-bs-target') || e.target.getAttribute('href'));
  closeTooltipsIn(pane);
});
// no double submission: while the server is working, the Run, scenario and set-all buttons wait
$(document).on('shiny:busy', function() { $('.run-control').prop('disabled', true); });
$(document).on('shiny:idle', function() { $('.run-control').prop('disabled', false); });
$(document).on('shown.bs.tab', '.navbar a[data-bs-toggle="tab"]', function() { window.scrollTo(0, 0); });
$(document).on('click', '.navbar a[data-bs-toggle="tab"]', function() {
  const menu = document.querySelector('.navbar-collapse.show');      // on a phone: close the menu once a page is
  if (menu) bootstrap.Collapse.getOrCreateInstance(menu).hide();     // chosen, also the page already shown
});
$(document).on('click', 'a.go-cite', function(e) {
  e.preventDefault();
  const t = document.querySelector('.navbar a[data-value="About"]');
  if (t) bootstrap.Tab.getOrCreateInstance(t).show();
  setTimeout(function() { const h = document.getElementById('how-to-cite'); if (h) h.scrollIntoView(); }, 50);
});
// anonymous counts (GoatCounter). Paths are set here, never the page address: a share link's settings stay out.
// allow_frame: the app is shown in a frame on Posit Connect Cloud, where count.js would otherwise count nothing.
window.goatcounter = Object.assign(window.goatcounter || {}, {no_onload: true, allow_frame: true});
const mQueue = [];
// count.js always sends the page's query string (q); the query holds a run's settings (share link), so it is
// sent empty: through count.js's own get_data hook, which goatcounter.url calls for every count.
function mReady() {
  const g = window.goatcounter; if (!g || !g.count || !g.get_data) return false;
  if (!g.mNoQuery) { const gd = g.get_data; g.get_data = function(v) { const d = gd(v); d.q = ''; return d; };
                     g.mNoQuery = true; }
  return true;
}
function mTrack(path, title, ev) {
  const c = {path: path, title: title || path, event: !!ev};
  if (mReady()) window.goatcounter.count(c); else mQueue.push(c);
}
function mFlush() { while (mQueue.length && mReady()) window.goatcounter.count(mQueue.shift()); }
document.addEventListener('DOMContentLoaded', function() {
  const s = document.querySelector('script[data-goatcounter]'); if (!s) return;
  if (window.goatcounter && window.goatcounter.count) mFlush(); else s.addEventListener('load', mFlush);
});
mTrack('/', 'Miletus');
function mSlug(t) { return t.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
$(document).on('shown.bs.tab', '.navbar a[data-bs-toggle="tab"]', function() {
  const v = this.getAttribute('data-value') || '';
  mTrack('/tab/' + mSlug(v), v);
  if (v === 'Compare') mTrack('compare-opened', 'Compare opened', true);
});
Shiny.addCustomMessageHandler('track', function(m) { mTrack(m.path, m.title, true); });
// toasts: a short message at the foot of the page that fades by itself (read out by screen readers, polite)
function mToast(text) {
  let box = document.getElementById('toasts');
  if (!box) { box = document.createElement('div'); box.id = 'toasts'; box.setAttribute('role', 'status');
              box.setAttribute('aria-live', 'polite'); document.body.appendChild(box); }
  const t = document.createElement('div'); t.className = 'm-toast'; t.textContent = text; box.appendChild(t);
  setTimeout(function() { t.classList.add('fade-out'); }, 3200);
  setTimeout(function() { t.remove(); }, 3800);
}
Shiny.addCustomMessageHandler('toast', function(m) { mToast(m.text); });
$(document).on('click', '#copy_link', function() {
  const ta = document.getElementById('share_url'); const url = ta ? ta.value : location.href;
  function done() { mToast('Share link copied'); mTrack('share-link-copied', 'Share link copied', true); }
  function fallback() {
    ta.focus(); ta.select(); let ok = false; try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    if (ok) done(); else mToast('The link could not be copied automatically. It is selected: copy it with Ctrl+C or ⌘C.');
  }
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(done, fallback);
  else fallback();
});
$(document).on('click', 'a.shiny-download-link', function() {
  const name = (this.textContent || 'file').trim();
  mToast((/csv/i.test(name) ? 'CSV download started: ' : 'Download started: ') + name);
  if (/csv/i.test(name)) mTrack('csv-downloaded-' + (this.id || 'file').replace(/^dl_/, ''), 'CSV downloaded: ' + name, true);
});
// pause: after IDLE minutes without input the session closes (nothing keeps the server awake); the same light
// overlay replaces Shiny's grey screen when the server closes the connection (timeout, redeploy). A click reloads:
// the page address holds the settings. Saved runs live in the closed session: the overlay says so.
(function() {
  const IDLE_MS = __IDLE_MINUTES__ * 60000;
  let last = Date.now(), paused = false, saved = 0;
  ['mousemove', 'mousedown', 'keydown', 'wheel', 'scroll', 'touchstart', 'input'].forEach(function(ev) {
    document.addEventListener(ev, function() { last = Date.now(); }, {passive: true, capture: true});
  });
  Shiny.addCustomMessageHandler('saved_count', function(n) { saved = n; });
  function pause() {
    if (paused) return; paused = true;
    const o = document.createElement('div'); o.id = 'pause-overlay';
    const b = document.createElement('button'); b.type = 'button'; b.className = 'pause-card';
    b.textContent = 'Session paused to save resources. Click to continue.';
    o.appendChild(b);
    if (saved > 0) { const n = document.createElement('p'); n.className = 'pause-note';
      n.textContent = (saved === 1 ? 'The saved run' : 'The ' + saved + ' saved runs') +
                      ' for Compare cannot be restored; the current settings will be restored.'; o.appendChild(n); }
    o.addEventListener('click', function() { location.reload(); });
    document.body.appendChild(o); b.focus();
  }
  $(document).on('shiny:disconnected', pause);
  if (IDLE_MS > 0) setInterval(function() {
    if (paused) return;
    if (document.getElementById('mc_cancel')) { last = Date.now(); return; }     // an uncertainty run goes on
    if (Date.now() - last >= IDLE_MS) { pause(); try { Shiny.shinyapp.$socket.close(); } catch (e) {} }
  }, 5000);
})();
Shiny.addCustomMessageHandler('set_url', function(s) {
  const url = s ? (location.pathname + '?s=' + s) : location.pathname;
  history.replaceState(null, '', url);
});
"""

app_ui = ui.page_navbar(
    page_start, page_model, page_results, page_compare, page_glossary, page_about,
    id='nav', title=ui.tags.span(ui.img(src=asset(LOGO_ON_DARK), alt='Miletus', class_='logo-wide'),
                                 ui.span(T.edition()[0], class_='edition-code'),
                                 ui.span('beta', class_='badge-beta')), selected='Getting Started',
    window_title=f'{T.edition_title()} (beta)', theme=THEME,
    navbar_options=ui.navbar_options(theme='dark'),    # light toggler and text on the dark frame (D38)
    header=ui.TagList(ui.head_content(ui.tags.link(rel='icon', href=asset('www/favicon.ico'), sizes='16x16 32x32 48x48'),
                                      ui.tags.link(rel='icon', type='image/svg+xml', href=asset(FAVICON)),
                                      ui.tags.link(rel='icon', type='image/png', sizes='32x32', href=asset('www/favicon-32.png')),
                                      ui.tags.link(rel='apple-touch-icon', sizes='180x180',
                                                   href=asset('www/apple-touch-icon.png')),
                                      ui.tags.script(src=f'plotly/plotly.min.js?v={plotly.__version__}'), ui.tags.script(JS.replace('__IDLE_MINUTES__', repr(IDLE_MINUTES))),
                                      ui.tags.script(src=GC_SCRIPT, async_=True, **{'data-goatcounter': GC_ENDPOINT})
                                      if ANALYTICS else None)),
    footer=ui.TagList(FOOTER, ui.div(ui.img(src=asset(LOGO), alt='', class_='loading-logo'),
                                     ui.p('Loading Miletus…', class_='loading-text'),
                                     id='app-loading', role='status', **{'aria-live': 'polite'})),
    fillable=False)


# ================================================================ server ====
def server(input, output, session):
    lam_override = reactive.value({})          # {lever: exact lambda} from a native-unit entry or a link
    request = reactive.value(None)             # (RunConfig or error text, sequence number): what to run next
    shap = reactive.value(None)
    saved = reactive.value([])                 # [(name, RunResult)], at most MAX_SAVED
    mc_key = reactive.value(None)              # the draws key (mc.draws_key) of this session's running uncertainty run
    ondemand = reactive.value({})
    wf_cache = {}                              # {content.settings_key: contributions.waterfall table} of saved runs

    def waterfall_of(cfg, end):
        """The step-by-step lever contributions of a saved run over 2026-end (None: no lever on), kept from the
        Results page."""
        if not C.active_levers(cfg):
            return None
        k = (T.settings_key(cfg), end)
        if k not in wf_cache:
            wf_cache[k] = C.waterfall(cfg, end)
        return wf_cache[k]              # {share key: on-demand Monte Carlo result}, this session
    upload = reactive.value(None)              # your budget file: dict(values, attachment) or dict(error)
    seq = [0]
    user_ran = reactive.value(False)           # a run was asked for on the Model page (its status shows there)
    custom_no = {}                             # {settings key: N} of the custom runs of this session (Custom run N)

    def inputs():
        return {k: input[k]() for k in M.INPUTS}

    def ask(cfg, go_results=False):
        with reactive.isolate():
            cur = request()
        if not (cur is not None and isinstance(cfg, RunConfig) and cur[0] == cfg):    # the same settings: not run again
            seq[0] += 1
            request.set((cfg, seq[0]))
        if go_results:
            ui.update_navset('nav', selected='Results')

    def set_controls(cfg):
        vals, lam = M.inputs_from_config(cfg)
        for L in LEVERS:
            ui.update_radio_buttons(f'lv_{L}', selected=vals[f'lv_{L}'])
            ui.update_slider(f'cs_{L}' if L in BLEND_LEVERS else f'lam_{L}',
                             value=vals[f'cs_{L}' if L in BLEND_LEVERS else f'lam_{L}'])
            if L in LN.ONE_NUMBER:                   # a typed value would override the settings being loaded
                session.send_input_message(f'nat_{L}', {'value': ''})
        ui.update_radio_buttons('replacement', selected=vals['replacement'])
        ui.update_text('const_rate', value=vals['const_rate'])
        ui.update_numeric('completion_rate', value=vals['completion_rate'])
        ui.update_numeric('completion_lag_months', value=vals['completion_lag_months'])
        ui.update_radio_buttons('ramp_choice', selected=vals['ramp_choice'])
        ui.update_numeric('ramp_year', value=vals['ramp_year'])
        ui.update_switch('decarbonisation', value=vals['decarbonisation'])
        ui.update_radio_buttons('absorb_choice', selected=vals['absorb_choice'])
        ui.update_numeric('absorb_year', value=vals['absorb_year'])
        ui.update_radio_buttons('budget', selected=vals['budget'])
        ui.update_radio_buttons('window_end', selected=vals['window_end'])
        ui.update_radio_buttons('user_mode', selected=vals['user_mode'])
        if vals['user_total'] is not None:
            ui.update_numeric('user_total', value=vals['user_total'])
        for t in TYPOLOGIES:
            for s in STAGES:
                ui.update_numeric(M.mult_id(t, s), value=vals[M.mult_id(t, s)])
        lam_override.set(lam)
        if cfg.user_budget_kt is not None:          # a link or a kept run: the values travel in the config
            up = upload()
            if up is None or up.get('values') != cfg.user_budget_kt:
                upload.set(dict(values=dict(cfg.user_budget_kt), attachment=None))

    # ---- your own budget: the uploaded file ----
    @reactive.effect
    @reactive.event(input.user_file)
    def _user_file():
        f = input.user_file()
        if not f:
            return
        info = f[0]
        try:
            with open(info['datapath'], 'rb') as fh:
                data = fh.read()
            upload.set(dict(values=BFILE.parse(data, info['name']), attachment=BFILE.attachment(data, info['name'])))
        except ValueError as e:
            upload.set(dict(error=str(e)))

    @render.ui
    def user_file_status():
        up = upload()
        if up is None:
            return help_('No file yet.')
        if 'error' in up:
            return ui.div(up['error'], class_='invalid-feedback d-block')
        v = up['values']
        src = up['attachment']['filename'] if up.get('attachment') else 'the shared link'
        return ui.div(f'Read from {src}: {len(v)} years, {tnum(sum(v.values()))} kt in 2026–2050.', class_='form-text')

    @render.download_button(filename='miletus_budget_template.csv')
    def dl_template():
        yield BFILE.template_csv()

    def config_now():
        try:
            with reactive.isolate():
                up = upload()
                kw = M.config_from_inputs(inputs(), lam_override(),
                                          None if up is None or 'error' in up else up['values'])
            return RunConfig(**kw)
        except ValueError as e:                           # a native entry out of range: refused, never replaced
            if isinstance(e, ValidationError):
                return M.validation_message(e)
            return str(e)

    @reactive.calc
    def settings_now():
        """The settings the Model page shows now, as a RunConfig (a text: they cannot be run as they are)."""
        up = upload()
        try:
            return RunConfig(**M.config_from_inputs(inputs(), lam_override(),
                                                    None if up is None or 'error' in up else up['values']))
        except ValueError:
            return 'invalid'

    def same_settings(a, b):
        """Every model setting and the reporting window equal (content.settings_key: the levers by level)."""
        return (isinstance(a, RunConfig) and isinstance(b, RunConfig) and a.window_end == b.window_end
                and T.settings_key(a) == T.settings_key(b))

    @reactive.calc
    def stale():
        """The Model page settings differ from those of the run shown."""
        res = need()
        return res is not None and not same_settings(settings_now(), res['cfg'])

    @render.ui
    def stale_note():
        if not stale():
            return None
        return ui.div('Settings changed. Press Run to update.',
                      class_='alert alert-warning py-2 small mb-2', role='status')

    def scenario_config(key):
        """A published scenario with every setting reset to it; the reporting window (a reporting choice, not a
        setting of the scenario) is kept."""
        win = input.window_end()
        return T.scenario_config(key, window_end=int(win) if win else 2050)

    # ---- the first run: a shared link, else the Reference ----
    @reactive.effect
    def _first():
        if request() is not None:
            return
        search = session.clientdata.url_search() or ''
        params = dict(x.split('=', 1) for x in search.lstrip('?').split('&') if '=' in x)
        if SH.PARAM in params:
            try:
                cfg = SH.decode(params[SH.PARAM])
            except ValidationError as e:
                ui.notification_show('The link holds settings that are not allowed: ' + M.validation_message(e)
                                     + ' The Reference is shown instead.', type='error', duration=12)
                ask(RunConfig())
                return
            except ValueError as e:
                ui.notification_show(f'{e} The Reference is shown instead.', type='error', duration=12)
                ask(RunConfig())
                return
            set_controls(cfg)
            ask(cfg, go_results=True)
            return
        ask(RunConfig())

    # ---- run and ready-made runs ----
    @reactive.effect
    @reactive.event(input.run)
    def _run():
        user_ran.set(True)
        ask(config_now())

    for bid, key in READY.items():
        def make_ready(bid=bid, key=key):
            @reactive.effect
            @reactive.event(input[bid])
            def _ready():
                cfg = scenario_config(key)
                set_controls(cfg)
                user_ran.set(True)
                ask(cfg)
        make_ready()

    for bid, level in ALL_LEVERS.items():
        def make_all(bid=bid, level=level):
            @reactive.effect
            @reactive.event(input[bid])
            def _all():
                for L in LEVERS:
                    ui.update_radio_buttons(f'lv_{L}', selected=level)
                    if L in LN.ONE_NUMBER:
                        session.send_input_message(f'nat_{L}', {'value': ''})
                lam_override.set({})
        make_all()

    # ---- custom levers: the slider (λ for L2, % of the way to TL for the others, D21) and native units ----
    for L in LEVERS:
        def make(L=L):
            blend = L in BLEND_LEVERS
            sid = f'cs_{L}' if blend else f'lam_{L}'

            def slider_of(x):
                """The slider position of an exact value (s or λ)."""
                return round(100.0 * x) if blend else round(x, 2)

            def nat_state():
                return (None, None)

            if L in LN.ONE_NUMBER:
                scale = LN.ONE_NUMBER[L]['display_scale']
                end_name = 'Theoretical Limit' if blend else 'Ambitious'
                end_level = 'tl' if blend else 'ambitious'

                @reactive.calc
                def _nat_state():
                    """(s or λ | None, error | None) of the native entry."""
                    try:
                        return M.native_entry(L, input[f'nat_{L}']()), None
                    except ValueError as e:
                        return None, str(e)
                nat_state = _nat_state

                @reactive.effect
                async def _nat_check():
                    x, err = _nat_state()
                    await session.send_custom_message('invalid', dict(id=f'nat_{L}', on=err is not None))
                    if x is not None:
                        with reactive.isolate():
                            if slider_of(x) != input[sid]():
                                ui.update_slider(sid, value=slider_of(x))

                @output(id=f'natinfo_{L}')
                @render.ui
                def _natinfo():
                    x, err = _nat_state()
                    lo, hi = LN.native_value(L, 'reference') * scale, LN.native_value(L, end_level) * scale
                    u = LN.ONE_NUMBER[L]['unit']
                    if err:
                        return ui.div(err, class_='invalid-feedback d-block')
                    base = f'Allowed: Reference {lo:.2f} to {end_name} {hi:.2f} {u}.'
                    if x is not None:
                        lev = LV.Blend(x) if blend else x
                        base += (f' In use: {LN.native_value(L, lev) * scale:.6g} {u} '
                                 + (f'({100 * x:.4g} % of the way to TL).' if blend else f'(λ = {x:.6g}).'))
                    return ui.div(base, class_='form-text')

            @reactive.effect
            @reactive.event(input[sid])
            def _slider():
                o = lam_override()
                if L in o:
                    x = o[L]['tl_share'] if isinstance(o[L], dict) else None if blend else o[L]
                    if x is None or slider_of(x) != input[sid]():
                        lam_override.set({k: v for k, v in o.items() if k != L})
                if L in LN.ONE_NUMBER:                 # the slider moved away from the typed value: the slider wins
                    with reactive.isolate():
                        x, err = nat_state()
                    if err is None and x is not None and slider_of(x) != input[sid]():
                        session.send_input_message(f'nat_{L}', {'value': ''})

            @output(id=f'natv_{L}')
            @render.ui
            def _natv():
                x, err = nat_state()
                if err:
                    return None
                o = lam_override().get(L)
                if x is None and isinstance(o, (int, float)) and blend:
                    return help_(f'Custom setting from a link: λ = {o:.6g} (Reference to Ambitious). Moving the '
                                 'slider replaces it.')
                if x is None:
                    x = (o['tl_share'] if isinstance(o, dict) else o) if o is not None else (
                        input[sid]() / 100.0 if blend else input[sid]())
                if blend:
                    lev = 'reference' if x == 0 else 'tl' if x == 1 else LV.Blend(x)
                else:
                    lev = float(x)
                return ui.p(ui.span('Gives: ', class_='fw-semibold'), level_value(L, lev), class_='small mb-1')
        make()

    # ---- the run ----
    @reactive.calc
    def result():
        req = request()
        if req is None:
            return None
        cfg, _ = req
        shap.set(None)
        if isinstance(cfg, str):
            return dict(error=cfg)
        t = time.perf_counter()
        r = run(cfg)
        end = cfg.window_end                 # every lever contribution over the reporting window (D41)
        single = C.single_lever(cfg, end) if C.active_levers(cfg) else None
        wf = C.waterfall(cfg, end) if C.active_levers(cfg) else None
        pre, pre_src = (C.precomputed_shapley(cfg), 'paper') if end == 2050 else (None, None)
        if pre is None and end == 2050:      # the precomputed splits cover 2026-2050 only
            pre, pre_src = C.menu_shapley(cfg), 'miletus'
        number = None
        if T.scenario_name(cfg) is None:
            number = custom_no.setdefault(T.settings_key(cfg), len(custom_no) + 1)
        return dict(r=r, cfg=cfg, single=single, wf=wf, shap_pre=pre, shap_src=pre_src, name=display_name(r, number),
                    seconds=time.perf_counter() - t)

    def need():
        res = result()
        if res is None or 'error' in res:
            return None
        return res

    def toast(text):
        """A short message that fades by itself (the page's mToast)."""
        reactive_send('toast', dict(text=text))

    def track(path, title):
        """An anonymous feature count (GoatCounter event): no numbers, no names; of the settings only the lever levels
        and the ramp of a run (run_combo, D36)."""
        reactive_send('track', dict(path=path, title=title))

    def reactive_send(kind, msg):
        asyncio.ensure_future(session.send_custom_message(kind, msg))

    @reactive.effect
    def _run_finished():
        res = result()
        with reactive.isolate():
            by_user = user_ran()
        if res is not None and 'error' not in res and by_user:
            toast(f'Run finished: {res["name"]}.')
            key = T.scenario_name(res['cfg'])
            if key is None:
                track('run-custom', 'Custom run')
            else:
                track('run-published-' + key.lower().replace(' ', '-'), f'Published run: {key}')
            # which lever combinations are run (D36): the settings code holds the ramp and the lever levels only
            track('run_combo/' + MX.code(res['cfg']), 'run_combo')

    @reactive.effect
    async def _url():
        """The page address always holds the Model page settings (the share-link encoding), so that a reload after a
        pause or a lost connection restores them. Settings that cannot be run as they are leave it unchanged."""
        cfg = settings_now()
        if not isinstance(cfg, RunConfig):
            res = need()
            if res is None:
                return
            cfg = res['cfg']
        await session.send_custom_message('set_url', SH.encode(cfg))

    @reactive.effect
    async def _saved_count():
        """The page is told how many runs are saved: they live in this session and cannot come back after a pause."""
        await session.send_custom_message('saved_count', len(saved()))

    def band_of(res):
        return select_band(res['r'], res['cfg'], ondemand().get(MC.draws_key(res['cfg'])))

    @render.ui
    def run_status():
        """The Model page shows no run name: only whether the last run asked for here is done (or why not)."""
        res = result()
        if not user_ran():
            return ui.span('Set the options below, then press Run.', class_='run-summary text-muted')
        if res is None:
            return ui.span('Running…', class_='run-summary text-muted')
        if 'error' in res:
            return ui.span('Not run: ' + res['error'], class_='run-summary text-danger')
        if stale():                                   # a setting changed since: the message no longer holds
            return None
        return ui.span('Run complete. ', ui.input_action_link('goto_results', 'Open Results'),
                       ui.span(f'  ({res["seconds"]:.2f} s)', class_='text-muted small'), class_='run-summary')

    @reactive.effect
    @reactive.event(input.goto_results)
    def _goto_results():
        ui.update_navset('nav', selected='Results')

    @render.ui
    def versions():
        """The model and data versions as every run record states them (miletus/record.py)."""
        m = REC.PAPER
        return ui.tags.ul(
            ui.tags.li(f'Model: {m["repository"]} version {m["version"]}, commit {m["commit"][:7]}.'),
            ui.tags.li(f'Miletus: version {MILETUS_VERSION}, commit {REC.miletus_version()[:7]}'
                       + (' (local changes)' if 'local changes' in REC.miletus_version() else '') + '.'),
            ui.tags.li(f'Data: pack {REC._paths.PACK}, frozen {REC.DATA_FROZEN}, SHA-256 {REC.data_sha256()[:12]}…'))

    @reactive.effect
    def _budget_choices():
        res = need()
        if res is None:
            return
        cfg = res['cfg']
        ch = {'AR': 'Budget: acquired rights (AR)', 'AtP': 'Budget: ability to pay (AtP)'}
        if cfg.budget == 'user':
            ch['user'] = 'User-defined budget' + (' (spread evenly)' if cfg.user_budget_total_kt is not None else '')
        ui.update_radio_buttons('annual_budget', choices=ch, selected=cfg.budget, inline=True)

    @render.ui
    def verdict_ui():
        res = need()
        if res is None:
            return None
        band, _, _ = band_of(res)
        r = res['r']
        rows = T.settings_rows(res['cfg'])
        tip = ui.tags.table(*[ui.tags.tr(ui.tags.td(k, class_='pe-2'), ui.tags.td(v)) for k, v in rows],
                            class_='run-settings small')
        head = ui.h4(res['name'], ' ', ui.tooltip(ui.span('ⓘ', class_='run-info', tabindex='0',
                                                          **{'aria-label': 'Settings of this run'}),
                                                  tip, placement='bottom', options={'customClass': 'run-settings-tip'}),
                     class_='run-name mb-2')
        custom = T.scenario_name(res['cfg']) is None
        return ui.div(head, ui.p(T.verdict(r, input.annual_budget(), band, name=res['name'] if custom else None),
                                 class_='verdict mb-0'))

    @render.ui
    def run_error():
        res = result()
        if res is None or 'error' not in res:
            return None
        return ui.div(ui.strong('The settings could not be run: '), res['error'], class_='alert alert-danger')

    @render.ui
    def run_status_chip():
        """The run's status (Settings of this run): a chip, its one-line explanation and any notes on the run."""
        res = need()
        if res is None:
            return None
        r = res['r']
        f = r.flags
        items = []
        if f['ar_budget_changed']:
            a = f['ar_budget']
            v = W.view(r)                    # over the reporting window; the default budget is the Reference run's
            items.append(f'Acquired-rights budget changed by {", ".join(a["reasons"])}: '
                         f'{tnum(W.view(reference_and_tl()[0], v["end"])["B_kt"]["AR"])} → {tnum(v["B_kt"]["AR"])} '
                         f'kt CO2e ({v["years"]}).')
        for o in f['outside_paper_range']:
            items.append(f'{o["option"]} = {o["value"]} is outside the tested range ({o["tested"]}).')
        # the uncertainty band is spoken of once, in the Uncertainty card
        if f['miletus_option_used']:
            items.append('Miletus option used: ' + '; '.join(f['miletus_options']) + '.')
        chip, line = T.SETTING_LABEL[r.setting]
        if line is None:
            line = '; '.join(r.setting_reasons)
            line = line[:1].upper() + line[1:] + '.'
        return ui.div(ui.div(ui.span(chip, class_=f'status-chip status-{r.setting}'), ' ', ui.span(line),
                             class_='run-status'),
                      ui.tags.ul(*[ui.tags.li(x, class_='flag') for x in items], class_='small mb-2') if items
                      else None)

    @render.ui
    def headline():
        res = need()
        if res is None:
            return None
        v = W.view(res['r'])
        band, _, _ = band_of(res)
        band = band or {}

        def mc(name):
            q = band.get(name)
            if not q:
                return ''
            s = f'(90 %: {fmt(name, q["p5"])}–{fmt(name, q["p95"])}'
            if q.get('probability_LoE_at_most_1') is not None:
                s += f'; within budget in {100 * q["probability_LoE_at_most_1"]:.0f} % of draws'
            return s + ')'

        def box(title, name, value, unit):
            return ui.value_box(title, fmt(name, value), ui.p(f'{unit} {mc(name)}'.strip()))

        r = res['r']
        principles = ['AR', 'AtP'] + (['user'] if v['B_kt']['user'] is not None else [])
        pname = {'AR': 'acquired rights', 'AtP': 'ability to pay', 'user': 'user-defined budget'}

        def loe_box(k):
            name = {'AR': 'LoE_AR', 'AtP': 'LoE_AtP', 'user': 'LoE_user'}[k]
            val = '–' if v['LoE'][k] is None else fmt('LoE_AR', v['LoE'][k])
            return ui.value_box(f'LoE, {pname[k]}', val,
                                ui.p(f'ratio to the budget {v["years"]} {mc(name)}'.strip()))

        years = {k: W.used_up_year(r, k, v['end']) for k in principles}
        used = ui.value_box(
            'Budget share used up',
            ui.div(*[ui.div(ui.span(f'{k if k != "user" else "Yours"} ', class_='used-up-key'),
                            str(y) if y is not None else f'not by {v["end"]}') for k, y in years.items()],
                   class_='used-up'),
            ui.p(f'the year the carbon since 2026 reaches NZ housing\'s {v["years"]} share'))
        boxes = [box(f'Embodied carbon {v["years"]}', 'carbon_kt', v['carbon_kt'], 'kt CO2e'),
                 *[loe_box(k) for k in principles], used]
        widths = [3] + [2] * len(principles) + [12 - 3 - 2 * len(principles)]
        return ui.layout_columns(*boxes, col_widths=tuple(widths))

    @render.ui
    def fig_annual():
        res = need()
        if res is None:
            return None
        _, annual, src = band_of(res)
        r = res['r']
        label = BAND_SOURCE_TEXT.get(src if src != 'precomputed_2050_only' else r.mc_band_source)
        return fig_html(CH.annual_carbon(r, input.annual_budget(), ref=reference_and_tl()[0], band=annual,
                                         band_label=label))

    @render.ui
    def fig_sits():
        res = need()
        if res is None:
            return None
        r = res['r']
        v = W.view(r)
        pts = [] if r.run_label == 'REF' else [('Reference', W.view(reference_and_tl()[0], v['end']),
                                                CH.palette()['runs']['reference'])]
        pts.append(('This run', v, CH.INK))
        return fig_html(CH.where_it_sits(pts, CH._budget_styles(v['B_kt']), v['years']))

    @render.ui
    def fig_lmdi():
        res = need()
        if res is None:
            return None
        r = res['r']
        if r.run_label == 'REF':
            return ui.p(T.LMDI_REFERENCE_NOTE, class_='mt-3')
        v = W.view(r)
        dec = DEC.lmdi_views(W.view(reference_and_tl()[0], v['end']), v)
        return fig_html(CH.lmdi_bars([('This run', dec)], v['years']))

    @render.ui
    def fig_cumulative():
        res = need()
        if res is None:
            return None
        band, _, _ = band_of(res)
        return fig_html(CH.cumulative(res['r'], band))

    # ---- uncertainty: precomputed, or the full Monte Carlo on demand ----
    @ui.bind_task_button(button_id='mc_go')
    @reactive.extended_task
    async def mc_task(settings, sid):
        return await asyncio.to_thread(_mc_job, settings, sid)

    @reactive.effect
    @reactive.event(input.mc_go)
    def _mc_go():
        res = need()
        if res is None or not ONDEMAND_MC:
            return
        if mc_task.status() == 'running':
            return
        MC_CANCEL.discard(session.id)
        mc_key.set(MC.draws_key(res['cfg']))
        mc_task.invoke(REC.settings(res['cfg']), session.id)
        track('mc-started', 'Uncertainty run started')

    @reactive.effect
    @reactive.event(input.mc_cancel)
    def _mc_cancel():
        if mc_task.status() == 'running':
            MC_CANCEL.add(session.id)

    @session.on_ended
    def _mc_session_ended():
        MC_CANCEL.add(session.id)       # a running or waiting job of this page stops; the next in line starts

    @reactive.effect
    def _mc_done():
        st = mc_task.status()
        if st == 'success':
            out = mc_task.result()
            with reactive.isolate():
                ondemand.set({**ondemand(), out['key']: out})
                mc_key.set(None)
            toast('Uncertainty band ready.')
            track('mc-finished', 'Uncertainty run finished')
        elif st == 'error':
            with reactive.isolate():
                mc_key.set(None)
            try:
                mc_task.result()
            except MCCancelled:
                ui.notification_show('The uncertainty run was cancelled.', type='message', duration=5)
            except MCJOB.WorkerFailed as e:
                print(f'uncertainty run failed: {e}', file=sys.stderr)
                ui.notification_show('The uncertainty run stopped before it finished. The results of the run are not affected.',
                                     type='error', duration=15)
            except Exception:
                ui.notification_show('The uncertainty run failed. Try again.', type='error', duration=10)

    @render.ui
    def uncertainty():
        res = need()
        if res is None:
            return None
        band, annual, src = band_of(res)
        cfg = res['cfg']
        v = W.view(res['r'])
        note = help_('Precomputed bands cover 2026–2050 with the AR and AtP budgets; About lists the runs that '
                     'have one.' if v['end'] == 2050 else 'About lists the runs that have a precomputed band.')
        if src not in ('none', 'precomputed_2050_only'):
            q = band['carbon_kt']
            return ui.div(ui.p(BAND_SOURCE_TEXT[src]),
                          ui.p(f'Carbon {v["years"]}: median {tnum(q["p50"])} kt, 90 % range {tnum(q["p5"])}–'
                               f'{tnum(q["p95"])} kt.', class_='small'),
                          ui.download_button('dl_band', 'Uncertainty band (CSV)', class_='btn-sm'), note)
        ok, why = MC.method_allows(cfg)
        if not ok:              # the setting that rules the band out, without the method's reason (About)
            return ui.div(ui.p(f'No uncertainty band for this run: {re.sub(r" [(][^)]*[)]", "", why)}.'))
        if not ONDEMAND_MC:
            if src == 'none':
                return ui.div(ui.p(ONDEMAND_OFF_TEXT))
            return ui.div(ui.p(BAND_SOURCE_TEXT[res['r'].mc_band_source] + f' The chart shows the annual band, '
                               f'{v["years"]}.'),
                          ui.p(f'Carbon {v["years"]}, uncertainty range: {WINDOW_ONLY_TEXT}', class_='small'),
                          ui.download_button('dl_band', 'Uncertainty band (CSV)', class_='btn-sm'), note)
        busy = mc_task.status() == 'running'
        if busy and mc_key() != MC.draws_key(cfg):
            return ui.div(ui.p('Another uncertainty run of this session is in progress.'),
                          ui.input_action_button('mc_cancel', 'Cancel it', class_='btn-sm btn-outline-secondary'),
                          ui.output_ui('mc_progress'))
        secs = MC.estimated_seconds()
        head = ('No precomputed band for this run.' if src == 'none' else
                f'Carbon {v["years"]}, uncertainty range: {WINDOW_ONLY_TEXT} The chart shows the annual band.')
        return ui.div(
            ui.p(head),
            ui.input_task_button('mc_go', f'Run full uncertainty (≈ {max(1, round(secs / 60))} min)',
                                 label_busy='Running the uncertainty…', class_='btn-sm'),
            ui.input_action_button('mc_cancel', 'Cancel', class_='btn-sm btn-outline-secondary ms-2')
            if busy else None,
            ui.output_ui('mc_progress'), note)

    @render.ui
    def mc_progress():
        if mc_task.status() != 'running':
            return None
        reactive.invalidate_later(1.0)
        st = MC_SESSION.get(session.id)
        if st is None:
            return None
        if st['phase'] == 'waiting':
            k = MCQ.position(st['ticket'])
            secs = MCQ.wait_seconds(st['ticket'], MC.estimated_seconds())
            where = 'next in the queue' if not k else f'number {k + 1} in the queue'
            return ui.div(f'Waiting: {where} (about {max(5, 5 * round(secs / 5))} s).', class_='small mt-2',
                          role='status')
        j, n = st['progress']
        pct = 0 if not n else 100 * j / n
        label = 'Preparing the draws…' if not n else f'{tnum(j)} of {tnum(n)} draws'
        return ui.div(ui.div(ui.div(class_='progress-bar', role='progressbar', style=f'width:{pct:.0f}%'),
                             class_='progress my-2', style='height:10px'), help_(label))

    @render.download_button(filename=lambda: f'miletus_{_r().run_label.replace(":", "").replace(" ", "_")}_uncertainty.csv')
    def dl_band():
        res = need()
        band, annual, src = band_of(res)
        a = W.in_window(annual, res['cfg'].window_end).copy()
        # the annual percentiles of a window shorter than 2050 are the run's own precomputed ones (its source)
        a.insert(0, 'source', res['r'].mc_band_source if src == 'precomputed_2050_only' else src)
        yield REC.csv_header(res['r'], what='annual uncertainty band') + a.to_csv(index=False)

    # ---- demand bands, stages, materials ----
    @render.ui
    def fig_bands():
        res = need()
        if res is None:
            return None
        r = res['r']
        return fig_html(CH.bands_stacked(V.display_bands(W.in_window(r.bands_annual, r.config.window_end)),
                                         input.bands_what()))

    @render.ui
    def fig_shares():
        res = need()
        if res is None:
            return None
        r = res['r']
        v = W.view(r)
        if v['end'] == 2050:
            totals = r.bands                 # the published 2026-2050 totals
        else:                                # the window's totals: the sum of its years, in the published band order
            a = W.in_window(r.bands_annual, v['end'])
            totals = (a.groupby('band', sort=False)[['floor_area_Mm2', 'carbon_kt']].sum()
                      .reindex(r.bands['band']).reset_index())
        return fig_html(CH.band_shares(V.display_bands(totals), v['years']))

    @render.ui
    def fig_stages():
        res = need()
        if res is None:
            return None
        r = res['r']
        return fig_html(CH.stacked_annual(W.in_window(V.stage_annual(r), r.config.window_end), CH.stage_colours(),
                                          f'Carbon by life-cycle stage and year, {W.view(r)["years"]}'))

    @render.ui
    def fig_materials():
        res = need()
        if res is None:
            return None
        r = res['r']
        df = V.material_annual(r)
        if df is None:                                  # runs with L8 (D24): the stage chart only, and why
            return help_(T.MATERIAL_UNAVAILABLE)
        return fig_html(CH.stacked_annual(W.in_window(df, r.config.window_end), CH.material_colours(),
                                          f'Carbon by material and year, {W.view(r)["years"]}'))

    # ---- lever contributions ----
    @render.ui
    def contrib():
        res = need()
        if res is None:
            return None
        if res['single'] is None:
            return help_('No lever is on.')
        key = ' · '.join(f'{L} {LV.LEVER_NAMES[L]}' for L in res['wf']['step_id'].iloc[1:])
        yrs = W.view(res['r'])['years']
        return ui.layout_columns(ui.div(fig_html(CH.single_lever(res['single'], yrs))),
                                 ui.div(fig_html(CH.waterfall(res['wf'], yrs)), help_('Key: ' + key)),
                                 col_widths=(5, 7))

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
            return 'Exact Shapley split (precomputed).'
        n = C.shapley_run_count(res['cfg'])
        return f'About {max(1, round(n * 0.022))} s ({tnum(n)} runs).'

    @reactive.effect
    @reactive.event(input.shapley_go)
    def _shapley():
        res = need()
        if res is None or res['single'] is None:
            return
        with ui.Progress() as p:
            p.set(message='Computing the exact Shapley split…')
            t = time.perf_counter()
            shap.set((C.shapley(res['cfg'], end=res['cfg'].window_end), time.perf_counter() - t))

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
        rows += [ui.tags.tr(ui.tags.td(f'{x.player} {x.name}'), ui.tags.td(f'{tnum(x.reduction)}'),
                            ui.tags.td(f'{100 * x.share_of_total:.1f} %')) for x in d.itertuples()]
        return ui.layout_columns(
            ui.div(fig_html(CH.shapley(df, W.view(res['r'])['years']))),
            ui.div(ui.tags.table(*rows, class_='table table-sm w-auto'),
                   None if secs is None else help_(f'Computed in {secs:.1f} s.')),
            col_widths={'sm': (12, 12), 'lg': (7, 5)})

    @render.ui
    def table():
        res = need()
        if res is None:
            return None
        r = res['r']
        end = W.view(r)['end']
        rows = [ui.tags.tr(ui.tags.th('Result'), ui.tags.th('Value'), ui.tags.th('Unit'))]
        for k, v in W.results(r, end).items():         # over the reporting window (D41)
            f = W.schema_name(k, end)
            if S.shown(f) and k not in ('run', 'scenario'):
                rows.append(ui.tags.tr(ui.tags.td(W.window_text(S.label(f), end),
                                                  title=W.window_text(S.help_text(f), end)),
                                       ui.tags.td(fmt(f, v)), ui.tags.td('' if S.unit(f) == 'text' else S.unit(f))))
        return ui.div(ui.tags.table(*rows, class_='table table-sm table-hover w-auto'),
                      help_('Hover a result for its meaning; the CSV holds every field.'),
                      None if end == 2050 else help_(f'{W.WHOLE_PERIOD_ONLY[0].capitalize()}, '
                                                     + ', '.join(W.WHOLE_PERIOD_ONLY[1:-1]) + ' and '
                                                     + W.WHOLE_PERIOD_ONLY[-1] + ': ' + WINDOW_ONLY_TEXT))

    @render.ui
    def more_results():
        res = need()
        if res is None:
            return None
        r = res['r']
        v = W.view(r)
        u = MR.per_unit(r, v['end'])

        def n(x, d=0):
            return '–' if x is None else tnum(x, d)

        th, td = ui.tags.th, ui.tags.td
        head = ui.tags.tr(th(''), th('Per person', ui.br(), ui.span('kg CO2e/yr', class_='fw-normal')),
                          th('Per new dwelling, upfront', ui.br(), ui.span('t CO2e', class_='fw-normal')),
                          th('Per new dwelling, all carbon', ui.br(), ui.span('t CO2e', class_='fw-normal')))
        rows = [ui.tags.tr(td(ui.strong(v['years']), class_='text-nowrap'), td(n(u['period']['kg_per_person_year'])),
                           td(n(u['period']['t_upfront_per_dwelling'], 1)), td(n(u['period']['t_per_dwelling'], 1)))]
        rows += [ui.tags.tr(td(str(y), class_='text-nowrap'), td(n(x['kg_per_person_year'])), td(n(x['t_upfront_per_dwelling'], 1)),
                            td(n(x['t_per_dwelling'], 1))) for y, x in u['years'].items()]
        per = ui.div(
            ui.h6('Per person and per new dwelling'),
            ui.div(ui.tags.table(head, *rows, class_='table table-sm w-auto'), class_='table-responsive'),
            help_('Upfront: A1–A5 and soil carbon. All carbon also includes the maintenance and replacement (B2/B4) '
                  'of every dwelling built since 2026. The first row is the whole reporting window.'))
        if not REFERENCE_VALUES:
            return ui.div(per)
        p = u['period']
        refs = MR.reference_values()
        ours = {'A1-A5': p['a1a5_kg_per_m2'], 'A4-A5': p['a4a5_kg_per_m2']}
        items = []
        for row in refs:
            if row['value'] is None:
                continue
            ref = MR.per_m2_reference(row)
            shown = (f'{tnum(row["value"], 1 if row["value"] < 10 else 0)} {row["unit"]}'
                     + (f' (= {tnum(ref)} kg CO2e/m2 over {row["reference_period_yr"]} years)'
                        if row['unit'].endswith('/yr') else ''))
            items.append(ui.div(
                ui.div(ui.strong(row['label']), f' ({row["stages"].replace("-", "–")})', title=row['source']),
                ui.div(f'Reference: {shown} · This run, {v["years"]}: {n(ours[row["stages"]])} kg CO2e/m2'),
                ui.div(row['basis'] + '. ' + row['scope_note'], class_='small text-muted'),
                ui.div('Source: ' + row['source'], class_='small text-muted'),
                class_='ref-item'))
        ref = ui.div(
            ui.h6('Comparison with reference values', class_='mt-3'),
            *items,
            ui.p(REFERENCE_CAVEAT, class_='small fw-semibold'),
            help_('This run: the carbon of the stages named, summed over the reporting window, per m2 of floor area '
                  'built (gross floor area of the case-study dwellings). Soil carbon and B2/B4 are left out, as in '
                  'the reference values. The references differ in country, floor-area basis and items counted '
                  '(under each reference), so the comparison is indicative only.'),
            ui.p('The EU method (Commission Delegated Regulation (EU) 2026/52) sets no numeric limits yet; '
                 'whole-life limits include B6 and C, which the model does not cover, so they are not compared.',
                 class_='small text-muted'))
        return ui.div(per, ref)

    @render.ui
    def settings_all():
        res = need()
        if res is None:
            return None
        d = REC.settings(res['cfg'])
        rows = [ui.tags.tr(ui.tags.th('Setting'), ui.tags.th('Value'))]
        for k, v in d.items():
            if k == 'user_budget_kt' and v:
                v = ', '.join(f'{y}: {x:g}' for y, x in v.items())
            rows.append(ui.tags.tr(ui.tags.td(k, title=T.neutral(DESC.get(k, ''))),
                                   ui.tags.td('–' if v in (None, {}, '') else str(v), class_='small')))
        return ui.div(ui.tags.table(*rows, class_='table table-sm w-auto'),
                      help_('Hover a setting for its meaning.'))

    # ---- share and save ----
    def page_url(cfg):
        cd = session.clientdata
        port = cd.url_port()
        host = f'{cd.url_protocol()}//{cd.url_hostname()}' + (f':{port}' if port else '')
        return f'{host}{cd.url_pathname()}?{SH.PARAM}={SH.encode(cfg)}'

    @reactive.effect
    @reactive.event(input.share_btn)
    def _share():
        res = need()
        if res is None:
            return
        url = page_url(res['cfg'])
        ui.modal_show(ui.modal(
            ui.p('This link opens Miletus with this run’s settings:'),
            ui.tags.textarea(url, readonly=True, rows=3, class_='form-control', onclick='this.select()', id='share_url'),
            ui.tags.button('Copy link', type='button', id='copy_link', class_='btn btn-sm btn-primary mt-2'),
            help_('The address in the browser shows the same link.'),
            title='Share link', easy_close=True, footer=ui.modal_button('Close')))

    @reactive.effect
    @reactive.event(input.save_btn)
    def _save():
        res = need()
        if res is None:
            return
        if len(saved()) >= MAX_SAVED:
            ui.notification_show(f'Up to {MAX_SAVED} runs can be saved. Remove one on the Compare page first.',
                                 type='warning', duration=6)
            return
        ui.modal_show(ui.modal(
            ui.input_text('save_name', 'Name of the run', value=res['name'][:40]),
            title='Saved run', easy_close=True,
            footer=ui.TagList(ui.modal_button('Cancel'),
                              ui.input_action_button('save_ok', 'Save', class_='btn-primary'))))

    @reactive.effect
    @reactive.event(input.save_ok)
    def _save_ok():
        res = need()
        if res is None:
            return
        name = (input.save_name() or res['name']).strip()[:40] or res['name']
        names = [n for n, _ in saved()]
        name = unique_name(name, names)
        if res['wf'] is not None:
            wf_cache[(T.settings_key(res['cfg']), res['cfg'].window_end)] = res['wf']
        saved.set(saved() + [(name, res['r'])])
        ui.modal_remove()
        toast(f'Saved “{name}”. See it on the Compare page.')

    @reactive.effect
    @reactive.event(input.compare_clear)
    def _clear():
        saved.set([])

    @reactive.effect
    def _cmp_choices():
        names = [n for n, _ in saved()]
        with reactive.isolate():
            cur = input.cmp_pick()
        ui.update_select('cmp_pick', choices=names, selected=cur if cur in names else (names[0] if names else None))

    @reactive.effect
    @reactive.event(input.cmp_remove)
    def _cmp_remove():
        pick = input.cmp_pick()
        saved.set([(n, r) for n, r in saved() if n != pick])

    @reactive.effect
    @reactive.event(input.cmp_rename)
    def _cmp_rename():
        pick, new = input.cmp_pick(), (input.cmp_name() or '').strip()[:40]
        names = [n for n, _ in saved()]
        if not new or pick not in names:
            ui.notification_show('Choose a saved run and type a new name.', type='warning', duration=5)
            return
        if new != pick and new in names:
            ui.notification_show(f'A saved run is already called “{new}”.', type='warning', duration=5)
            return
        saved.set([(new if n == pick else n, r) for n, r in saved()])
        ui.update_select('cmp_pick', selected=new)
        ui.update_text('cmp_name', value='')

    def compare_lmdi(runs, views, end, yrs):
        """Compare: the LMDI split of each saved run against the Reference over the same window (D45); a run that is the
        Reference has no change to split and is named in a note instead."""
        ref = W.view(reference_and_tl()[0], end)
        items = [(n, DEC.lmdi_views(ref, v)) for (n, r), v in zip(runs, views) if r.run_label != 'REF']
        refs = [n for n, r in runs if r.run_label == 'REF']
        out = [fig_html(CH.lmdi_bars(items, yrs))] if items else []
        if refs:
            out.append(help_(T.lmdi_reference_runs(refs)))
        out.append(help_(CH.LMDI_CAPTION))
        return out

    @render.ui
    def compare():
        runs = saved()
        if not runs:
            return ui.div(ui.h2('Comparison of saved runs', class_='page-title'),
                          ui.p(f'No saved runs yet. Press “Save this run” on the Results page (up to {MAX_SAVED}).'))
        end = int(input.window_end() or 2050)
        views = [W.view(r, end) for _, r in runs]
        yrs = f'2026–{end}'

        def num(name, v):
            return fmt(name, v)

        def cut(v):
            return 'none: within the budget' if v is None or v <= 0 else fmt('remaining_reduction_AR', v)

        rows_def = [(f'Embodied carbon {yrs} (kt CO2e)', [num('carbon_kt', v['carbon_kt']) for v in views]),
                    ('LoE, acquired rights', [num('LoE_AR', v['LoE']['AR']) for v in views]),
                    ('LoE, ability to pay', [num('LoE_AtP', v['LoE']['AtP']) for v in views]),
                    ('Further cut needed, AR', [cut(v['remaining_reduction']['AR']) for v in views]),
                    (f'New floor area {yrs} (Mm2)', [num('floor_area_Mm2', v['floor_area_Mm2']) for v in views]),
                    (f'New dwellings {yrs}', [num('dwellings_built', v['dwellings_built']) for v in views])]
        if any(v['B_kt']['user'] is not None for v in views):
            rows_def.append(('LoE, own budget', ['–' if v['LoE']['user'] is None else num('LoE_AR', v['LoE']['user'])
                                                 for v in views]))
        head = ui.tags.tr(ui.tags.th(''), *[ui.tags.th(n) for n, _ in runs])
        rows = [ui.tags.tr(ui.tags.td(lab), *[ui.tags.td(x) for x in vals]) for lab, vals in rows_def]
        rows.append(ui.tags.tr(ui.tags.td('Run label'), *[ui.tags.td(r.run_label, class_='small text-muted')
                                                        for _, r in runs]))
        own = sorted({r.config.window_end for _, r in runs} - {end})
        note = (f'Figures are for {yrs}, the reporting window on the Model page.'
                + (' Runs made with another window are shown over this one.' if own else ''))
        return ui.div(
            ui.h2('Comparison of saved runs', class_='page-title'), help_(note),
            ui.div(ui.tags.table(head, *rows, class_='table table-sm w-auto'), class_='table-responsive'),
            ui.layout_columns(ui.div(fig_html(CH.compare_annual(runs, end))),
                              ui.div(fig_html(CH.compare_cumulative_bands(runs, end))),
                              col_widths={'sm': (12, 12), 'lg': (6, 6)}),
            ui.h5('Floor area and carbon intensity', class_='mt-4 mb-0'),
            ui.p('Cumulative over the reporting window', class_='card-subtitle-line mb-2'),
            ui.layout_columns(
                ui.div(fig_html(CH.where_it_sits(
                    [(n, v, CH.compare_colours()[i % len(CH.compare_colours())])
                     for i, ((n, _), v) in enumerate(zip(runs, views))],
                    CH.compare_budgets([n for n, _ in runs], views), yrs, title=f'Reporting window {yrs}')),
                       help_(CH.SITS_CAPTION + ' ' + T.SITS_NOTE)),
                ui.div(*compare_lmdi(runs, views, end, yrs)),
                col_widths={'sm': (12, 12), 'lg': (6, 6)}),
            ui.div(fig_html(CH.compare_waterfalls([n for n, _ in runs], [waterfall_of(r.config, end) for _, r in runs],
                                                  yrs)),
                   help_(f'Lever contributions: {yrs}, one scale for every run. Key: '
                         + ' · '.join(f'{L} {LV.LEVER_NAMES[L]}' for L in LEVERS))))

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
        r = _r()
        up = upload()
        att = None
        if r.config.user_budget_kt is not None and up and up.get('values') == r.config.user_budget_kt:
            att = up.get('attachment')
        yield REC.run_record_json(r, att)


app = App(app_ui, server, static_assets={'/plotly': PLOTLY_JS, '/www': os.path.join(APP_DIR, 'www')})
# A public app shows no Python error text: any unexpected failure in an output gives this
# plain message (the full traceback still goes to the server log).
app.sanitize_errors = True
app.sanitize_error_msg = 'This output could not be drawn. Change a setting or press Run again.'
