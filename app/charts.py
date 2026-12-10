"""Plotly charts of a run result, coloured with the published palette (app/palette.toml). Drawing only: every number
comes from run() and miletus.contributions / miletus.views."""
from __future__ import annotations

import functools
import os
import tomllib

import plotly.graph_objects as go

import schema as S
from miletus import window as W

import plotly.io as pio

# Neutrals and font from app/_brand.yml (the fixed neutrals of the published figures, figures/style.py)
_BRAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_brand.yml')


@functools.lru_cache(maxsize=1)
def brand():
    from brand_yml import Brand
    return Brand.from_yaml(_BRAND)


_P = brand().color.palette
INK, MUTED, GRID, KEY_GREY = _P['ink'], _P['axis-grey'], _P['grid'], '#E6E6E6'   # KEY_GREY: legend swatch (style.py)
FONT = dict(family='Inter, system-ui, Arial, sans-serif', size=13, color=INK)

# One Plotly template matching the page: white ground, light grid, the page font, ink text, no heavy lines.
pio.templates['miletus'] = go.layout.Template(layout=dict(
    font=FONT, title=dict(x=0, font=dict(size=15, color=INK, weight=600)),
    plot_bgcolor='white', paper_bgcolor='white', colorway=[INK, MUTED],
    xaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=MUTED, tickfont=dict(color=INK), automargin=True, title=dict(standoff=12)),
    yaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=MUTED, tickfont=dict(color=INK), automargin=True, title=dict(standoff=12)),
    legend=dict(orientation='h', y=-0.18, x=0, font=dict(size=12)),
    hoverlabel=dict(font=dict(family=FONT['family'], size=13), bgcolor='white', bordercolor=GRID),
    margin=dict(l=72, r=24, t=56, b=48)))
TEMPLATE = 'miletus'
STRATEGY_OF = {'L1': 'avoid', 'L2': 'avoid', 'L3': 'avoid', 'L4': 'avoid', 'L5': 'avoid',
               'L6': 'switch', 'L7': 'switch', 'L8': 'switch', 'L9': 'improve', 'L10': 'improve'}


@functools.lru_cache(maxsize=1)
def palette():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'palette.toml'), 'rb') as fh:
        return tomllib.load(fh)


def run_colour(run_label):
    r = palette()['runs']
    return {'REF': r['reference'], 'pathway-moderate': r['moderate'], 'pathway-ambitious': r['ambitious'],
            'TL': r['theoretical_limit']}.get(run_label, INK)


def band_colour(display_id):
    p = palette()
    if display_id == 'released_tl':
        return p['components']['released_tl']
    key = {'growth': 'population_growth', 'smaller_households': 'household_size_change'}.get(display_id, display_id)
    return p['demand_bands'][key]


def _layout(fig, title, ytitle, height=380):
    fig.update_layout(template=TEMPLATE, title=dict(text=title), height=height, hovermode='x unified')
    fig.update_yaxes(title=ytitle, zeroline=True)
    return fig


def annual_carbon(r, budget=None, ref=None, band=None, band_label=None):
    """Annual embodied carbon 2026-2050 against the AR or AtP budget (`budget`, default the run's view); the Reference
    as a grey line when the run is not the Reference (`ref`: the Reference result); the Monte Carlo band `band`
    (annual percentiles, any source) when given."""
    budget = budget or r.budget
    a = r.annual
    pb = palette()['boundaries']
    col = run_colour(r.run_label)
    fig = go.Figure()
    if band is not None:
        tint = col if col != INK else MUTED
        for lo, hi, op, name in (('p5', 'p95', 0.22, 'Uncertainty 5–95 %'), ('p25', 'p75', 0.42, 'Uncertainty 25–75 %')):
            fig.add_trace(go.Scatter(x=band['year'], y=band[f'carbon_kt_{hi}'], mode='lines', line=dict(width=0),
                                     showlegend=False, hoverinfo='skip'))
            fig.add_trace(go.Scatter(x=band['year'], y=band[f'carbon_kt_{lo}'], mode='lines', line=dict(width=0),
                                     fill='tonexty', fillcolor=_rgba(tint, op), name=name,
                                     hovertemplate='%{y:,.0f}'))
    if ref is not None and r.run_label != 'REF':
        fig.add_trace(go.Scatter(x=ref.annual['year'], y=ref.annual['carbon_kt'], mode='lines', name='Reference',
                                 line=dict(color='#A6A6A6', width=2, dash='dash'), hovertemplate='%{y:,.0f} kt'))
    fig.add_trace(go.Scatter(x=a['year'], y=a['carbon_kt'], mode='lines+markers', name='This run',
                             line=dict(color=col, width=3), marker=dict(size=6, color=col, line=dict(color=INK, width=1)),
                             hovertemplate='%{y:,.0f} kt'))
    if budget == 'user':
        ub = W.user_budget_annual(r.config)
        if ub is not None:
            spread = r.config.user_budget_total_kt is not None
            fig.add_trace(go.Scatter(x=list(ub.index), y=ub.values, mode='lines',
                                     name='Your budget' + (' (spread evenly)' if spread else ''),
                                     line=dict(color=INK, width=2.5, dash='dashdot' if spread else 'solid'),
                                     hovertemplate='%{y:,.0f} kt'))
    else:
        key, name, dash = (('B_AR_kt', 'Budget, acquired rights', 'solid') if budget == 'AR'
                           else ('B_AtP_kt', 'Budget, ability to pay', 'dot'))
        fig.add_trace(go.Scatter(x=a['year'], y=a[key], mode='lines', name=name,
                                 line=dict(color=pb['acquired_rights' if budget == 'AR' else 'ability_to_pay'],
                                           width=2.5, dash=dash), hovertemplate='%{y:,.0f} kt'))
    end = W.view(r)['end']
    if end < int(a['year'].max()):                 # the reporting window: the years after it are shaded
        fig.add_vrect(x0=end + 0.5, x1=int(a['year'].max()) + 0.5, fillcolor=MUTED, opacity=0.12, line_width=0,
                      annotation_text=f'after the reporting window (2026–{end})', annotation_position='top left',
                      annotation_font_size=11)
    title = 'Annual embodied carbon, 2026–2050'
    if band_label:
        title += f'<br><sup>{band_label}</sup>'
    return _layout(fig, title, 'kt CO2e per year', 420)


def cumulative(r, band=None):
    """Cumulative carbon over the reporting window against the budgets (AR, AtP and your own, when set; the 5-95 %
    range of the Monte Carlo band `band` for that window, any source, as an error bar); committed carbon after 2050
    beside it as a range, for the 2050 window only."""
    v = W.view(r)
    yrs = v['years']
    pb = palette()['boundaries']
    col = run_colour(r.run_label)
    fig = go.Figure()
    err = None
    if band and 'carbon_kt' in band:
        q = band['carbon_kt']
        err = dict(type='data', symmetric=False, array=[q['p95'] - v['carbon_kt']],
                   arrayminus=[v['carbon_kt'] - q['p5']], color=MUTED, thickness=1.5, width=8)
    fig.add_trace(go.Bar(x=[f'Embodied carbon<br>{yrs}'], y=[v['carbon_kt']], marker_color=col, error_y=err,
                         name=S.label('carbon_kt'), hovertemplate='%{y:,.0f} kt'))
    fig.add_trace(go.Bar(x=[f'Budget AR<br>{yrs}'], y=[v['B_kt']['AR']], marker_color=pb['acquired_rights'],
                         name=S.label('B_AR_kt'), hovertemplate='%{y:,.0f} kt'))
    fig.add_trace(go.Bar(x=[f'Budget AtP<br>{yrs}'], y=[v['B_kt']['AtP']], marker_color=pb['ability_to_pay'],
                         name=S.label('B_AtP_kt'), hovertemplate='%{y:,.0f} kt'))
    if v['B_kt']['user'] is not None:
        fig.add_trace(go.Bar(x=[f'Your budget<br>{yrs}'], y=[v['B_kt']['user']], marker_color=INK,
                             name='Your budget', hovertemplate='%{y:,.0f} kt'))
    if v['committed'] is not None:
        lo, hi = v['committed']
        fig.add_trace(go.Bar(x=['Committed<br>after 2050'], y=[hi - lo], base=[lo],
                             marker=dict(color=palette()['life_cycle_stages']['committed_c1_c4'], line=dict(color=MUTED)),
                             name='Committed after 2050 (range)',
                             hovertemplate=f'{lo:,.0f} – {hi:,.0f} kt<extra></extra>'))
    fig.update_layout(showlegend=False, barmode='overlay', hovermode='closest')
    return _layout(fig, 'Cumulative carbon and budgets', 'kt CO2e')


def bands_stacked(display_annual, what):
    """Floor area or carbon by display band and year, stacked (negative bands below zero), as the paper's Fig. 9.1 /
    9.2 draw them. display_annual: views.display_bands(r.bands_annual)."""
    col = 'floor_area_Mm2' if what == 'floor' else 'carbon_kt'
    d = display_annual
    fig = go.Figure()
    for disp in d['display'].drop_duplicates():
        g = d[d['display'] == disp]
        if (g[col].abs() < 1e-12).all():
            continue
        fig.add_trace(go.Bar(x=g['year'], y=g[col], name=g['label'].iloc[0], marker_color=band_colour(disp),
                             hovertemplate=f'{g["label"].iloc[0]}: ' + ('%{y:,.2f} Mm2' if what == 'floor'
                                                                      else '%{y:,.0f} kt') + '<extra></extra>'))
    fig.update_layout(barmode='relative', hovermode='closest', bargap=0.15)
    return _layout(fig, ('New floor area' if what == 'floor' else 'Embodied carbon') + ' by demand band and year',
                   'Mm2 per year' if what == 'floor' else 'kt CO2e per year', 430)


def band_shares(display):
    """Each display band's share of the floor area and of the carbon, 2026-2050 (two bars per band)."""
    d = display.copy()
    fa, c = d['floor_area_Mm2'].sum(), d['carbon_kt'].sum()
    d['fa_share'], d['c_share'] = 100 * d['floor_area_Mm2'] / fa, 100 * d['carbon_kt'] / c
    d = d[(d['fa_share'].abs() > 1e-9) | (d['c_share'].abs() > 1e-9)]
    fig = go.Figure()
    fig.add_trace(go.Bar(y=d['label'], x=d['fa_share'], orientation='h', name='Share of floor area', showlegend=False,
                         marker=dict(color=[band_colour(b) for b in d['display']], opacity=0.55,
                                     pattern=dict(shape='/', fgcolor=INK, size=6, solidity=0.25),
                                     line=dict(color=INK, width=0.8)),
                         hovertemplate='%{y}: %{x:.1f} % of floor area<extra></extra>'))
    fig.add_trace(go.Bar(y=d['label'], x=d['c_share'], orientation='h', name='Share of carbon', showlegend=False,
                         marker=dict(color=[band_colour(b) for b in d['display']], line=dict(color=INK, width=0.8)),
                         hovertemplate='%{y}: %{x:.1f} % of carbon<extra></extra>'))
    # legend key: neutral swatches (the bars take each band's colour), hatched = floor area, solid = carbon
    fig.add_trace(go.Bar(y=[None], x=[None], orientation='h', name='Floor area (hatched)', hoverinfo='skip',
                         marker=dict(color=KEY_GREY, pattern=dict(shape='/', fgcolor=INK, size=6, solidity=0.35),
                                     line=dict(color=INK, width=0.8))))
    fig.add_trace(go.Bar(y=[None], x=[None], orientation='h', name='Carbon (solid)', hoverinfo='skip',
                         marker=dict(color=KEY_GREY, line=dict(color=INK, width=0.8))))
    fig.update_layout(barmode='group', hovermode='closest', yaxis=dict(autorange='reversed'))
    fig = _layout(fig, 'Share of floor area and of carbon, 2026–2050', '', 60 + 46 * max(len(d), 2) + 90)
    fig.update_xaxes(title='% of the 2026–2050 total', ticksuffix=' %')
    return fig


def stacked_annual(df, colours, title):
    """Annual carbon stacked by part (columns of df other than year)."""
    fig = go.Figure()
    for c in df.columns:
        if c == 'year' or (df[c].abs() < 1e-12).all():
            continue
        fig.add_trace(go.Bar(x=df['year'], y=df[c], name=c, marker_color=colours[c],
                             hovertemplate=f'{c}: ' + '%{y:,.0f} kt<extra></extra>'))
    fig.update_layout(barmode='relative', hovermode='closest', bargap=0.15)
    return _layout(fig, title, 'kt CO2e per year', 400)


def stage_colours():
    p = palette()['life_cycle_stages']
    import miletus.views as V
    return {label: p[key] for _, label, key in V.STAGES}


def material_colours():
    p = palette()['materials']
    import miletus.views as V
    return {label: p[key] for _, label, key in V.MATERIALS}


def single_lever(df):
    p = palette()['strategies']
    fig = go.Figure(go.Bar(y=[f'{r.lever} {r.name}' for r in df.itertuples()], x=df['reduction_carbon_kt'],
                           orientation='h', marker_color=[p[STRATEGY_OF[x]] for x in df['lever']],
                           hovertemplate='%{y}: %{x:,.0f} kt less<extra></extra>'))
    fig.update_layout(showlegend=False, hovermode='closest', yaxis=dict(autorange='reversed'))
    fig = _layout(fig, 'Each lever alone: carbon saved, 2026–2050', '', 60 + 34 * max(len(df), 2))
    fig.update_xaxes(title='kt CO2e saved')
    return fig


STRATEGY_LABEL = {'avoid': 'Avoid (L1–L5)', 'switch': 'Switch (L6–L8)', 'improve': 'Improve (L9, L10)'}


def waterfall(df):
    """Step by step in PAS 2080 order, vertical, as the published waterfall: no levers, each lever's step (short code
    on the axis, full name in the hover) coloured by its strategy, all levers. A step that raises carbon is grey."""
    p = palette()['strategies']
    steps = df.iloc[1:]
    start, end = float(df['carbon_kt'].iloc[0]), float(df['carbon_kt'].iloc[-1])
    codes = ['No levers'] + [s_.step_id for s_ in steps.itertuples()] + ['All levers']
    fig = go.Figure()
    fig.add_trace(go.Bar(x=[codes[0], codes[-1]], y=[start, end], marker_color=INK, name='Total', showlegend=False,
                         hovertemplate='%{x}: %{y:,.0f} kt<extra></extra>'))
    prev, shown = start, set()
    for s_ in steps.itertuples():
        now = float(s_.carbon_kt)
        strat = STRATEGY_OF[s_.step_id]
        name = s_.label.lstrip('+ ')
        fig.add_trace(go.Bar(x=[s_.step_id], y=[abs(prev - now)], base=[min(prev, now)],
                             marker_color=p[strat] if now <= prev else MUTED, name=STRATEGY_LABEL[strat],
                             legendgroup=strat, showlegend=strat not in shown, customdata=[[prev - now, now, name]],
                             hovertemplate='%{customdata[2]}: %{customdata[0]:,.0f} kt saved, '
                                           '%{customdata[1]:,.0f} kt left<extra></extra>'))
        shown.add(strat)
        prev = now
    fig.update_layout(barmode='overlay', hovermode='closest', bargap=0.25,
                      xaxis=dict(categoryorder='array', categoryarray=codes))
    fig = _layout(fig, 'Step by step (PAS 2080 order): carbon 2026–2050', 'kt CO2e', 420)
    fig.update_yaxes(rangemode='tozero')
    return fig


def compare_annual(runs):
    """Annual carbon of saved runs on one chart. runs: [(name, RunResult)]."""
    p = palette()                       # four distinct palette colours (up to four saved runs)
    cols = [INK, p['strategies']['avoid'], p['materials']['steel'], p['strategies']['switch']]
    fig = go.Figure()
    for i, (name, r) in enumerate(runs):
        fig.add_trace(go.Scatter(x=r.annual['year'], y=r.annual['carbon_kt'], mode='lines+markers', name=name,
                                 line=dict(color=cols[i % len(cols)], width=2.5), marker=dict(size=5),
                                 hovertemplate=f'{name}: ' + '%{y:,.0f} kt<extra></extra>'))
    if runs:
        a = runs[0][1].annual
        pb = palette()['boundaries']
        fig.add_trace(go.Scatter(x=a['year'], y=a['B_AR_kt'], mode='lines', name='Budget, acquired rights',
                                 line=dict(color=pb['acquired_rights'], width=2)))
    return _layout(fig, 'Annual embodied carbon of the saved runs', 'kt CO2e per year', 420)


def shapley(df):
    p = palette()['strategies']
    d = df[df['metric'] == 'carbon_kt']
    fig = go.Figure(go.Bar(y=[f'{r.player} {r.name}' for r in d.itertuples()], x=d['reduction'], orientation='h',
                           marker_color=[p[STRATEGY_OF[x]] for x in d['player']],
                           customdata=d['share_of_total'] * 100,
                           hovertemplate='%{y}: %{x:,.0f} kt (%{customdata:.1f} %)<extra></extra>'))
    fig.update_layout(showlegend=False, hovermode='closest', yaxis=dict(autorange='reversed'))
    fig = _layout(fig, 'Exact Shapley split of the carbon saved, 2026–2050', '', 60 + 34 * max(len(d), 2))
    fig.update_xaxes(title='kt CO2e saved')
    return fig


def _rgba(hex_colour, alpha):
    h = hex_colour.lstrip('#')
    return f'rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})'
