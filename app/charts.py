"""Plotly charts of a run result, coloured with the published palette (app/palette.toml). Drawing only: every number
comes from run() and miletus.contributions / miletus.views."""
from __future__ import annotations

import functools
import os
import tomllib

import plotly.graph_objects as go

import schema as S
from schema import tnum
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

# One Plotly template matching the page: white ground, light grid, the page font, ink text, no heavy lines. Text
# sizes from the page's type scale (D39): titles 16 px, ticks, legend, labels and hover 13 px.
pio.templates['miletus'] = go.layout.Template(layout=dict(
    font=FONT, title=dict(x=0, font=dict(size=16, color=INK, weight=600)),
    plot_bgcolor='white', paper_bgcolor='white', colorway=[INK, MUTED],
    xaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=MUTED, tickfont=dict(color=INK), automargin=True, title=dict(standoff=12)),
    yaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=MUTED, tickfont=dict(color=INK), automargin=True, title=dict(standoff=12)),
    legend=dict(orientation='h', y=-0.18, x=0, font=dict(size=13)),
    hoverlabel=dict(font=dict(family=FONT['family'], size=13), bgcolor='white', bordercolor=GRID),
    separators='.\u202f',                 # thousands as a narrow no-break space (U+202F, a thin space that never breaks a number), as on the pages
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


def year_axis(fig):
    """An axis of years: whole years only (a short reporting window would otherwise get ticks such as 2026.5), from
    half a year before the first year to half a year after the last (D41: the axis ends with the window; Plotly's own
    padding would reach past it on a narrow screen)."""
    xs = _years(fig)
    fig.update_xaxes(tickformat='d', dtick=1 if len(xs) <= 12 else None)
    if xs:
        fig.update_xaxes(range=[min(xs) - 0.5, max(xs) + 0.5], autorange=False)
    return fig


def _years(fig):
    return {float(x) for tr in fig.data if getattr(tr, 'x', None) is not None for x in tr.x
            if isinstance(x, (int, float)) or hasattr(x, '__float__')}


def annual_carbon(r, budget=None, ref=None, band=None, band_label=None):
    """Annual embodied carbon over the run's reporting window 2026-end (no year after it) against the AR or AtP budget
    (`budget`, default the run's view); the Reference as a grey line when the run is not the Reference (`ref`: the
    Reference result); the Monte Carlo band `band` (annual percentiles, any source) when given."""
    budget = budget or r.budget
    end = W.view(r)['end']
    a = W.in_window(r.annual, end)
    if band is not None:
        band = W.in_window(band, end)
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
        ra = W.in_window(ref.annual, end)
        fig.add_trace(go.Scatter(x=ra['year'], y=ra['carbon_kt'], mode='lines', name='Reference',
                                 line=dict(color='#A6A6A6', width=2, dash='dash'), hovertemplate='%{y:,.0f} kt'))
    fig.add_trace(go.Scatter(x=a['year'], y=a['carbon_kt'], mode='lines+markers', name='This run',
                             line=dict(color=col, width=3), marker=dict(size=6, color=col, line=dict(color=INK, width=1)),
                             hovertemplate='%{y:,.0f} kt'))
    if budget == 'user':
        ub = W.user_budget_annual(r.config)
        if ub is not None:
            ub = ub[ub.index <= end]
            spread = r.config.user_budget_total_kt is not None
            fig.add_trace(go.Scatter(x=list(ub.index), y=ub.values, mode='lines',
                                     name='User-defined budget' + (' (spread evenly)' if spread else ''),
                                     line=dict(color=INK, width=2.5, dash='dashdot' if spread else 'solid'),
                                     hovertemplate='%{y:,.0f} kt'))
    else:
        key, name, dash = (('B_AR_kt', 'Budget, acquired rights', 'solid') if budget == 'AR'
                           else ('B_AtP_kt', 'Budget, ability to pay', 'dot'))
        fig.add_trace(go.Scatter(x=a['year'], y=a[key], mode='lines', name=name,
                                 line=dict(color=pb['acquired_rights' if budget == 'AR' else 'ability_to_pay'],
                                           width=2.5, dash=dash), hovertemplate='%{y:,.0f} kt'))
    title = f'Annual embodied carbon, 2026–{end}'
    if band_label:
        title += f'<br><span style="font-size:13px;font-weight:400">{band_label}</span>'   # 13 px: the scale's small step
    return year_axis(_layout(fig, title, 'kt CO2e per year', 420))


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
        fig.add_trace(go.Bar(x=[f'User-defined budget<br>{yrs}'], y=[v['B_kt']['user']], marker_color=INK,
                             name='User-defined budget', hovertemplate='%{y:,.0f} kt'))
    n_main = len(fig.data)
    if v['committed'] is not None:
        # committed after 2050: a column at the midpoint of its range, the range as an error bar labelled "range";
        # set apart from the 2026-2050 columns by a dashed rule (it is not part of the total)
        lo, hi = v['committed']
        mid = (lo + hi) / 2.0
        x = 'Committed<br>after 2050'
        fig.add_trace(go.Bar(x=[x], y=[mid], marker=dict(color=palette()['life_cycle_stages']['committed_c1_c4'],
                                                       line=dict(color=MUTED, width=1)),
                             error_y=dict(type='data', symmetric=False, array=[hi - mid], arrayminus=[mid - lo],
                                          color=INK, thickness=1.5, width=10),
                             name='Committed after 2050', customdata=[[lo, hi]],
                             hovertemplate='Committed after 2050: midpoint %{y:,.0f} kt, range %{customdata[0]:,.0f}'
                                           '–%{customdata[1]:,.0f} kt (not in the total)<extra></extra>'))
        fig.add_annotation(x=x, y=hi, text='range', showarrow=False, xshift=30, yshift=0, font=dict(size=13, color=MUTED))
        fig.add_shape(type='line', xref='x', yref='paper', x0=n_main - 0.5, x1=n_main - 0.5, y0=0, y1=1,
                      line=dict(color=MUTED, width=1, dash='dash'))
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
    return year_axis(_layout(fig, ('New floor area' if what == 'floor' else 'Embodied carbon')
                             + ' by demand band and year', 'Mm2 per year' if what == 'floor' else 'kt CO2e per year',
                             430))


def band_shares(display, years='2026–2050'):
    """Each display band's share of the floor area and of the carbon over `years` (two bars per band)."""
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
    fig = _layout(fig, f'Share of floor area and of carbon, {years}', '', 60 + 46 * max(len(d), 2) + 90)
    fig.update_xaxes(title=f'% of the {years} total', ticksuffix=' %')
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
    return year_axis(_layout(fig, title, 'kt CO2e per year', 400))


def stage_colours():
    p = palette()['life_cycle_stages']
    import miletus.views as V
    return {label: p[key] for _, label, key in V.STAGES}


def material_colours():
    p = palette()['materials']
    import miletus.views as V
    return {label: p[key] for _, label, key in V.MATERIALS}


def single_lever(df, years='2026–2050'):
    p = palette()['strategies']
    fig = go.Figure(go.Bar(y=[f'{r.lever} {r.name}' for r in df.itertuples()], x=df['reduction_carbon_kt'],
                           orientation='h', marker_color=[p[STRATEGY_OF[x]] for x in df['lever']],
                           hovertemplate='%{y}: %{x:,.0f} kt less<extra></extra>'))
    fig.update_layout(showlegend=False, hovermode='closest', yaxis=dict(autorange='reversed'))
    fig = _layout(fig, f'Carbon saved by each lever alone, {years}', '', 150 + 34 * max(len(df), 2))   # title and axis title need about 150 px
    fig.update_xaxes(title='kt CO2e saved')
    return fig


STRATEGY_LABEL = {'avoid': 'Avoid (L1–L5)', 'switch': 'Switch (L6–L8)', 'improve': 'Improve (L9, L10)'}


def waterfall(df, years='2026–2050'):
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
    fig = _layout(fig, f'Carbon after each lever in PAS 2080 order, {years}', 'kt CO2e', 420)
    fig.update_yaxes(rangemode='tozero')
    return fig


def compare_waterfalls(names, wfs, years='2026–2050'):
    """Lever contributions per saved run as small multiples: one vertical waterfall per run (as waterfall: PAS 2080
    order, coloured by strategy, a step that raises carbon grey), side by side for two runs and two by two for three
    or four, on one shared y-axis scale. wfs: the run's contributions.waterfall table, or None for a run without
    levers (a short note in its panel)."""
    from plotly.subplots import make_subplots
    p = palette()['strategies']
    n = len(names)
    cols = 1 if n == 1 else 2
    rows = 1 if n <= 2 else 2
    fig = make_subplots(rows=rows, cols=cols, shared_yaxes='all', subplot_titles=list(names),
                        horizontal_spacing=0.08, vertical_spacing=0.2)
    shown = set()
    for i, (name, df) in enumerate(zip(names, wfs)):
        r, c = i // cols + 1, i % cols + 1
        if df is None or len(df) < 2:
            fig.add_trace(go.Bar(x=['No levers'], y=[0], marker_color='rgba(0,0,0,0)', showlegend=False,
                                 hoverinfo='skip'), row=r, col=c)
            fig.add_annotation(text='No levers in this run: nothing to split.', showarrow=False,
                               xref=f'x{i + 1 if i else ""} domain', yref=f'y{i + 1 if i else ""} domain',
                               x=0.5, y=0.5, font=dict(color=MUTED, size=13))
            fig.update_xaxes(showticklabels=False, row=r, col=c)
            continue
        steps = df.iloc[1:]
        start, end = float(df['carbon_kt'].iloc[0]), float(df['carbon_kt'].iloc[-1])
        codes = ['No levers'] + [s_.step_id for s_ in steps.itertuples()] + ['All levers']
        fig.add_trace(go.Bar(x=[codes[0], codes[-1]], y=[start, end], marker_color=INK, showlegend=False,
                             hovertemplate=f'{name}<br>%{{x}}: %{{y:,.0f}} kt<extra></extra>'), row=r, col=c)
        prev = start
        for s_ in steps.itertuples():
            now = float(s_.carbon_kt)
            strat = STRATEGY_OF[s_.step_id]
            label = s_.label.lstrip('+ ')
            fig.add_trace(go.Bar(x=[s_.step_id], y=[abs(prev - now)], base=[min(prev, now)],
                                 marker_color=p[strat] if now <= prev else MUTED, name=STRATEGY_LABEL[strat],
                                 legendgroup=strat, showlegend=strat not in shown,
                                 customdata=[[prev - now, now, label]],
                                 hovertemplate=f'{name}<br>' + '%{customdata[2]}: %{customdata[0]:,.0f} kt saved, '
                                               '%{customdata[1]:,.0f} kt left<extra></extra>'), row=r, col=c)
            shown.add(strat)
            prev = now
        fig.update_xaxes(categoryorder='array', categoryarray=codes, row=r, col=c)
    fig.update_layout(barmode='overlay', hovermode='closest', bargap=0.25)
    fig = _layout(fig, f'Carbon after each lever in PAS 2080 order, per run, {years}', None,
                  380 if rows == 1 else 640)
    fig.update_layout(hovermode='closest', margin=dict(t=90))
    fig.update_yaxes(rangemode='tozero')
    for r in range(1, rows + 1):
        fig.update_yaxes(title='kt CO2e', row=r, col=1)
    return fig


def compare_colours():
    p = palette()                       # four distinct palette colours (up to four saved runs)
    return [INK, p['strategies']['avoid'], p['materials']['steel'], p['strategies']['switch']]


def compare_annual(runs, end=2050):
    """Annual carbon of saved runs on one chart over the reporting window 2026-end (no year after it).
    runs: [(name, RunResult)]."""
    cols = compare_colours()
    fig = go.Figure()
    for i, (name, r) in enumerate(runs):
        ra = W.in_window(r.annual, end)
        fig.add_trace(go.Scatter(x=ra['year'], y=ra['carbon_kt'], mode='lines+markers', name=name,
                                 line=dict(color=cols[i % len(cols)], width=2.5), marker=dict(size=5),
                                 hovertemplate=f'{name}: ' + '%{y:,.0f} kt<extra></extra>'))
    if runs:
        a = W.in_window(runs[0][1].annual, end)
        pb = palette()['boundaries']
        fig.add_trace(go.Scatter(x=a['year'], y=a['B_AR_kt'], mode='lines', name='Budget, acquired rights',
                                 line=dict(color=pb['acquired_rights'], width=2)))
    return year_axis(_layout(fig, f'Annual embodied carbon of the saved runs, 2026–{end}', 'kt CO2e per year', 420))


def _names(runs):
    return [n if len(n) <= 18 else n[:17] + '…' for n, _ in runs]


def compare_cumulative_bands(runs, end=2050):
    """Cumulative carbon 2026-end of each saved run, stacked by demand band (the Results colours); negative bands
    below zero, so the stack nets to the run's carbon. runs: [(name, RunResult)]."""
    from miletus import views as V
    x = _names(runs)
    per = []
    for _, r in runs:
        d = V.display_bands(r.bands_annual)
        d = d[(d['year'] >= 2026) & (d['year'] <= end)]
        per.append(d.groupby(['display', 'label'], sort=False)['carbon_kt'].sum())
    fig = go.Figure()
    seen = []
    for g in per:
        for k in g.index:
            if k not in seen:
                seen.append(k)
    for disp, label in seen:
        ys = [float(g.get((disp, label), 0.0)) for g in per]
        if all(abs(y) < 1e-9 for y in ys):
            continue
        fig.add_trace(go.Bar(x=x, y=ys, name=label, marker_color=band_colour(disp),
                             hovertemplate=f'{label}: ' + '%{y:,.0f} kt<extra></extra>'))
    tot = [W.view(r, end)['carbon_kt'] for _, r in runs]
    fig.add_trace(go.Scatter(x=x, y=tot, mode='markers+text', text=[f'{tnum(t)}' for t in tot], textposition='top center',
                             marker=dict(symbol='line-ew-open', size=26, color=INK, line=dict(width=2)),
                             name='Total', hovertemplate='Total: %{y:,.0f} kt<extra></extra>'))
    fig.update_layout(barmode='relative', hovermode='closest')
    pos = [sum(max(0.0, float(g.get(k, 0.0))) for k in seen) for g in per]
    neg = [sum(min(0.0, float(g.get(k, 0.0))) for k in seen) for g in per]
    span = max(max(pos + [0.0]) - min(neg + [0.0]), 1.0)
    fig = _layout(fig, f'Cumulative carbon 2026–{end} by demand band', 'kt CO2e', 420)
    fig.update_yaxes(range=[min(neg + [0.0]) - 0.05 * span, max(pos + tot + [0.0]) + 0.14 * span])
    return fig


def shapley(df, years='2026–2050'):
    p = palette()['strategies']
    d = df[df['metric'] == 'carbon_kt']
    fig = go.Figure(go.Bar(y=[f'{r.player} {r.name}' for r in d.itertuples()], x=d['reduction'], orientation='h',
                           marker_color=[p[STRATEGY_OF[x]] for x in d['player']],
                           customdata=d['share_of_total'] * 100,
                           hovertemplate='%{y}: %{x:,.0f} kt (%{customdata:.1f} %)<extra></extra>'))
    fig.update_layout(showlegend=False, hovermode='closest', yaxis=dict(autorange='reversed'))
    fig = _layout(fig, f'Exact Shapley split of the carbon saved, {years}', '', 150 + 34 * max(len(d), 2))
    fig.update_xaxes(title='kt CO2e saved')
    return fig


def _rgba(hex_colour, alpha):
    h = hex_colour.lstrip('#')
    return f'rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})'


# ---------------------------------------------------------------- where this run sits ----
SITS_CAPTION = 'Below a budget line: within that budget.'


def _budget_styles(B):
    """[(label, kt, colour, dash)] of the window's budgets B ({'AR', 'AtP', 'user'}), in the styles of the annual
    chart: AR solid, AtP dotted (the boundary colours), your budget ink dash-dot."""
    pb = palette()['boundaries']
    out = [('Budget, acquired rights', B['AR'], pb['acquired_rights'], 'solid'),
           ('Budget, ability to pay', B['AtP'], pb['ability_to_pay'], 'dot')]
    if B.get('user') is not None:
        out.append(('User-defined budget', B['user'], INK, 'dashdot'))
    return out


def where_it_sits(points, budgets, years, title=None):
    """Floor area against carbon per m² (D42). points: [(name, view, colour)] with view = window.view(run, end): x is the
    new floor area of the window (Mm2), y the window's embodied carbon ÷ that floor area (kt / Mm2 = kg CO2e per m2),
    so x × y is the window's total carbon (the headline). Each point has a faint rectangle from the origin (its area is
    the total). budgets: [(label, kt, colour, dash)]; each is drawn as the curve x × y = kt (every point on it uses
    exactly that budget)."""
    fig = go.Figure()
    xs = [v['floor_area_Mm2'] for _, v, _ in points]
    ys = [v['carbon_kt'] / v['floor_area_Mm2'] for _, v, _ in points]
    xmax, ymax = 1.15 * max(xs), 1.2 * max(ys)
    for (name, v, col), x, y in zip(points, xs, ys):
        fig.add_shape(type='rect', x0=0, y0=0, x1=x, y1=y, line=dict(color=col, width=1),
                      fillcolor=_rgba(col, 0.08), layer='below')
    for label, kt, col, dash in budgets:
        lo = kt / ymax                                  # where the curve enters the plot at its top
        n = 160
        cx = [lo + (xmax - lo) * i / (n - 1) for i in range(n)]
        fig.add_trace(go.Scatter(x=cx, y=[kt / x for x in cx], mode='lines', name=label,
                                 line=dict(color=col, width=2.5, dash=dash),
                                 customdata=[kt] * n,
                                 hovertemplate=f'{label}: ' + '%{customdata:,.0f} kt CO2e<extra></extra>'))
    for (name, v, col), x, y in zip(points, xs, ys):
        loe = ' · '.join(f'LoE {k} {v["LoE"][k]:.2f}' for k in ('AR', 'AtP', 'user') if v['LoE'].get(k))
        fig.add_trace(go.Scatter(
            x=[x], y=[y], mode='markers', name=name,
            marker=dict(size=13, color=col, line=dict(color=INK, width=1.5)), customdata=[[v['carbon_kt']]],
            hovertemplate=(f'<b>{name}</b><br>Floor area %{{x:,.2f}} Mm²<br>Carbon per m² %{{y:,.0f}} kg CO2e<br>'
                           'Total carbon %{customdata[0]:,.0f} kt CO2e<br>' + loe + '<extra></extra>')))
    fig = _layout(fig, title or f'Reporting window {years}', 'Carbon per m² (kg CO2e)', 440)
    fig.update_layout(hovermode='closest', separators='. ')
    fig.update_xaxes(title='New floor area (Mm²)', range=[0, xmax], zeroline=True)
    fig.update_yaxes(range=[0, ymax], ticklabelstandoff=8)   # the two 0 labels at the origin do not touch
    return fig


DRIVERS = (('area', 'Less floor area (sufficiency)', 'Less floor area<br>(sufficiency)'),
           ('intensity', 'Less carbon per m² (efficiency)', 'Less carbon per m²<br>(efficiency)'))
LMDI_TITLE = 'Reduction from Reference by driver'
LMDI_CAPTION = 'Split by LMDI decomposition (Ang 2004). The per-lever split is shown under Lever contributions.'
INCREASE = MUTED                    # an effect that adds carbon: the muted neutral grey (style.NEUTRALS)


def _driver_colours():
    st = palette()['strategies']
    return {'area': st['avoid'], 'intensity': st['switch']}   # L1-L5 act on floor area; L6-L10 on carbon per m²


def _lmdi_bar(dec, key):
    """(x, text, hover) of one LMDI effect: x is the reduction (positive) or, for an effect that adds carbon, minus
    the increase, so it plots to the left of zero."""
    d, share = dec[key], dec[f'share_{key}']
    if abs(d) < 0.5:                                    # no change, e.g. L9 and L10 leave the floor area as it is
        return 0.0, '0', 'No change<br>0 % of the total change'
    what = 'Reduction' if d < 0 else 'Increase'
    n = (lambda v: f'{v:,.0f}'.replace(',', '\u202f'))          # as the pages: thousands by a narrow space (tnum)
    pct = '–' if share is None else f'{100 * share:.0f} %'
    text = n(-d) if d < 0 else '+' + n(d)
    return -d, text, f'{what} {n(abs(d))} kt CO2e<br>{pct} of the total change'


def lmdi_bars(items, years, title=None):
    """The LMDI split of the change in carbon from the Reference (D45). items: [(name, dec)] with dec =
    decomposition.lmdi(); one item: one bar per driver; several (Compare): one group per run, a bar per driver. A
    reduction is a positive bar in the driver's colour; an effect that adds carbon is a bar left of zero in grey."""
    cols = _driver_colours()
    fig = go.Figure()
    single = len(items) == 1
    xs_all = []
    for key, label, short in DRIVERS:
        for inc in (False, True):
            ys, xs, texts, hovers = [], [], [], []
            for name, dec in items:
                x, text, hover = _lmdi_bar(dec, key)
                if (dec[key] > 0) != inc:
                    continue
                ys.append(short if single else name)
                xs.append(x)
                texts.append(text)
                hovers.append(f'<b>{label}</b>' + ('' if single else f' · {name}') + f'<br>{hover}')
                xs_all.append(x)
            if not ys:
                continue
            fig.add_trace(go.Bar(
                x=xs, y=ys, orientation='h', name='Increase in carbon' if inc else label,
                legendgroup='inc' if inc else key,
                showlegend=(inc or not single) and not (inc and any(t.legendgroup == 'inc' for t in fig.data)),
                offsetgroup=None if single else key,
                marker=dict(color=INCREASE if inc else cols[key], line=dict(width=0)),
                text=texts, textposition='outside', cliponaxis=False,
                hovertext=hovers, hovertemplate='%{hovertext}<extra></extra>'))
    hi = max([0.0] + xs_all)
    lo = min([0.0] + xs_all)
    pad = 0.4 * max(hi - lo, 1.0)                        # room for the value labels outside the bars
    fig = _layout(fig, title or LMDI_TITLE, None, 440 if single else max(440, 160 + 110 * len(items)))
    fig.update_layout(hovermode='closest', barmode='overlay' if single else 'group', bargap=0.5,
                      separators='. ', legend=dict(orientation='h', yanchor='top', y=-0.3, x=0),
                      margin=dict(b=120))
    fig.update_xaxes(title=f'kt CO2e, {years}', range=[lo - (pad if lo < 0 else 0), hi + pad], tickformat=',.0f',
                     zeroline=True, zerolinecolor=INK, zerolinewidth=1)
    order = [short for _, _, short in DRIVERS] if single else [name for name, _ in items]
    # each category's label on a line of its own above its bars, so the bars and their values keep the full width
    # on a phone (left-hand tick labels took half of a 320 px chart)
    fig.update_yaxes(title=None, categoryorder='array', categoryarray=order, range=[len(order) - 0.5, -0.75],
                     showticklabels=False)
    names = [label for _, label, _ in DRIVERS] if single else order
    for i, text in enumerate(names):
        fig.add_annotation(x=0, xref='paper', xanchor='left', y=i - (0.27 if single else 0.36), yref='y',
                           yanchor='bottom', text=text, showarrow=False, font=dict(size=13, color=INK),
                           bgcolor='rgba(255,255,255,0.9)')
    return fig


def compare_budgets(names, views):
    """The AR and AtP budget curves of saved runs for where_it_sits: one curve per distinct window budget. Runs whose
    budget differs (a changed completion rate, lag or carbon factors changes the AR budget) get their own curve, named
    with the runs it belongs to."""
    out = []
    for key, label, colour, dash in (('AR', 'Budget, acquired rights', palette()['boundaries']['acquired_rights'], 'solid'),
                                     ('AtP', 'Budget, ability to pay', palette()['boundaries']['ability_to_pay'], 'dot')):
        groups = {}
        for n, v in zip(names, views):
            b = v['B_kt'][key]
            k = next((g for g in groups if abs(g - b) <= 1e-9 * abs(g)), b)
            groups.setdefault(k, []).append(n)
        for b, ns in groups.items():
            out.append((label if len(groups) == 1 else f'{label} ({", ".join(ns)})', b, colour, dash))
    return out
