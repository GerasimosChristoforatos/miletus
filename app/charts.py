"""Plotly charts of a run result, coloured with the paper's palette (app/palette.toml). Drawing only: every number
comes from run() and miletus.contributions / miletus.views."""
from __future__ import annotations

import functools
import os
import tomllib

import plotly.graph_objects as go

import schema as S

INK, MUTED, GRID = '#1A1A1A', '#6E6E6E', '#E0E0E0'     # the paper's fixed neutrals (figures/style.py)
FONT = dict(family='Arial, Helvetica, sans-serif', size=13, color=INK)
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
    fig.update_layout(title=dict(text=title, x=0, font=dict(size=15)), font=FONT, height=height,
                      plot_bgcolor='white', paper_bgcolor='white', margin=dict(l=70, r=20, t=50, b=50),
                      legend=dict(orientation='h', y=-0.18, x=0), hovermode='x unified')
    fig.update_yaxes(title=ytitle, gridcolor=GRID, zeroline=True, zerolinecolor=MUTED)
    fig.update_xaxes(gridcolor=GRID)
    return fig


def annual_carbon(r):
    """Annual embodied carbon 2026-2050 against the chosen budget, with the Monte Carlo band when available."""
    a = r.annual
    pb = palette()['boundaries']
    col = run_colour(r.run_label)
    fig = go.Figure()
    if r.mc_band_annual is not None:
        b = r.mc_band_annual
        for lo, hi, op, name in (('p5', 'p95', 0.25, 'Uncertainty 5–95 %'), ('p25', 'p75', 0.45, 'Uncertainty 25–75 %')):
            fig.add_trace(go.Scatter(x=b['year'], y=b[f'carbon_kt_{hi}'], mode='lines', line=dict(width=0),
                                     showlegend=False, hoverinfo='skip'))
            fig.add_trace(go.Scatter(x=b['year'], y=b[f'carbon_kt_{lo}'], mode='lines', line=dict(width=0),
                                     fill='tonexty', fillcolor=_rgba(col if col != INK else MUTED, op), name=name,
                                     hovertemplate='%{y:,.0f}'))
    fig.add_trace(go.Scatter(x=a['year'], y=a['carbon_kt'], mode='lines+markers', name=S.label('carbon_kt'),
                             line=dict(color=col, width=3), marker=dict(size=6, color=col, line=dict(color=INK, width=1)),
                             hovertemplate='%{y:,.0f} kt'))
    key, name, dash = (('B_AR_kt', 'Budget, acquired rights', 'solid') if r.budget == 'AR'
                       else ('B_AtP_kt', 'Budget, ability to pay', 'dot'))
    fig.add_trace(go.Scatter(x=a['year'], y=a[key], mode='lines', name=name,
                             line=dict(color=pb['acquired_rights' if r.budget == 'AR' else 'ability_to_pay'],
                                       width=2.5, dash=dash), hovertemplate='%{y:,.0f} kt'))
    return _layout(fig, 'Annual embodied carbon, 2026–2050', 'kt CO2e per year')


def cumulative(r):
    """Cumulative carbon 2026-2050 against both budgets; committed carbon after 2050 beside it as a range."""
    m = r.metrics
    pb = palette()['boundaries']
    col = run_colour(r.run_label)
    fig = go.Figure()
    err = None
    if r.mc_band and 'carbon_kt' in r.mc_band:
        q = r.mc_band['carbon_kt']
        err = dict(type='data', symmetric=False, array=[q['p95'] - m['carbon_kt']],
                   arrayminus=[m['carbon_kt'] - q['p5']], color=MUTED, thickness=1.5, width=8)
    fig.add_trace(go.Bar(x=['Embodied carbon<br>2026–2050'], y=[m['carbon_kt']], marker_color=col, error_y=err,
                         name=S.label('carbon_kt'), hovertemplate='%{y:,.0f} kt'))
    fig.add_trace(go.Bar(x=['Budget AR<br>2026–2050'], y=[m['B_AR_kt']], marker_color=pb['acquired_rights'],
                         name=S.label('B_AR_kt'), hovertemplate='%{y:,.0f} kt'))
    fig.add_trace(go.Bar(x=['Budget AtP<br>2026–2050'], y=[m['B_AtP_kt']], marker_color=pb['ability_to_pay'],
                         name=S.label('B_AtP_kt'), hovertemplate='%{y:,.0f} kt'))
    lo, hi = m['committed_lower_kt'], m['committed_upper_kt']
    fig.add_trace(go.Bar(x=['Committed<br>after 2050'], y=[hi - lo], base=[lo],
                         marker=dict(color=palette()['life_cycle_stages']['committed_c1_c4'], line=dict(color=MUTED)),
                         name='Committed after 2050 (range)',
                         hovertemplate=f'{lo:,.0f} – {hi:,.0f} kt<extra></extra>'))
    fig.update_layout(showlegend=False, barmode='overlay', hovermode='closest')
    return _layout(fig, 'Cumulative carbon and budgets', 'kt CO2e')


def bands(display, what):
    """Floor area or carbon 2026-2050 by display band (the paper's merge)."""
    col = 'floor_area_Mm2' if what == 'floor' else 'carbon_kt'
    fig = go.Figure(go.Bar(x=display['label'], y=display[col], marker_color=[band_colour(b) for b in display['display']],
                           hovertemplate='%{x}: %{y:,.2f}<extra></extra>' if what == 'floor'
                           else '%{x}: %{y:,.0f} kt<extra></extra>'))
    fig.update_layout(showlegend=False, hovermode='closest')
    return _layout(fig, 'New floor area by demand band, 2026–2050' if what == 'floor'
                   else 'Embodied carbon by demand band, 2026–2050', 'Mm2' if what == 'floor' else 'kt CO2e', 360)


def single_lever(df):
    p = palette()['strategies']
    fig = go.Figure(go.Bar(y=[f'{r.lever} {r.name}' for r in df.itertuples()], x=df['reduction_carbon_kt'],
                           orientation='h', marker_color=[p[STRATEGY_OF[x]] for x in df['lever']],
                           hovertemplate='%{y}: %{x:,.0f} kt less<extra></extra>'))
    fig.update_layout(showlegend=False, hovermode='closest', yaxis=dict(autorange='reversed'))
    fig = _layout(fig, 'Each lever alone: carbon saved, 2026–2050', '', 60 + 34 * max(len(df), 2))
    fig.update_xaxes(title='kt CO2e saved')
    return fig


def waterfall(df):
    p = palette()['strategies']
    steps = df.iloc[1:]
    fig = go.Figure(go.Waterfall(
        x=['No levers'] + [s.label.lstrip('+ ') for s in steps.itertuples()] + ['All levers'],
        measure=['absolute'] + ['relative'] * len(steps) + ['total'],
        y=[df['carbon_kt'].iloc[0]] + list(-steps['reduction_carbon_kt']) + [0],
        decreasing=dict(marker=dict(color=p['avoid'])), increasing=dict(marker=dict(color=MUTED)),
        totals=dict(marker=dict(color=INK)), connector=dict(line=dict(color=GRID)),
        hovertemplate='%{x}: %{y:,.0f} kt<extra></extra>'))
    fig.update_layout(showlegend=False, hovermode='closest')
    return _layout(fig, 'Step by step (PAS 2080 order): carbon 2026–2050', 'kt CO2e', 400)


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
