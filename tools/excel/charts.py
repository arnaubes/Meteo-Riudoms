"""
Gràfics de l'Excel de l'estació de Riudoms (matplotlib → PNG).

Criteris: una sola escala vertical per panell (mai doble eix), línies fines,
graella en línia fina i clara, etiquetes directes només als extrems, colors
semàntics validats (màx = vermell, mín = blau) i parelles de colors validades
per a daltonisme.
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

# ─── Estil ────────────────────────────────────────────────────────────────────
FONT_DIR = '/usr/share/fonts/truetype/google-fonts/ofl/firasans'
FAMILY = 'DejaVu Sans'
if os.path.isdir(FONT_DIR):
    for fn in os.listdir(FONT_DIR):
        if fn.endswith('.ttf') and 'Italic' not in fn:
            font_manager.fontManager.addfont(os.path.join(FONT_DIR, fn))
    FAMILY = 'Fira Sans'

INK, INK2, GRID, SURF = '#191919', '#666666', '#e6e6e6', '#ffffff'
RED, BLUE, GRAY = '#ec4647', '#257de0', '#5f5f5f'
VIOLET, GREEN, AQUA, ORANGE = '#6a4ce2', '#008a17', '#00b894', '#f47230'
YEAR_COLORS = [BLUE, ORANGE, AQUA]
MESOS_C = ['gen', 'feb', 'març', 'abr', 'maig', 'juny', 'jul', 'ag', 'set', 'oct', 'nov', 'des']
DPI = 150

plt.rcParams.update({
    'font.family': FAMILY, 'font.size': 9, 'text.color': INK,
    'axes.edgecolor': GRID, 'axes.linewidth': 0.8, 'axes.labelcolor': INK2,
    'axes.titlesize': 10.5, 'axes.titleweight': 'semibold', 'axes.titlelocation': 'left',
    'axes.titlecolor': INK, 'axes.titlepad': 8,
    'xtick.color': INK2, 'ytick.color': INK2, 'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'xtick.major.size': 0, 'ytick.major.size': 0,
    'axes.grid': True, 'axes.axisbelow': True, 'axes.grid.axis': 'y', 'grid.color': GRID, 'grid.linewidth': 0.6, 'grid.linestyle': '-',
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.spines.left': False,
    'legend.frameon': False, 'legend.fontsize': 8, 'legend.labelcolor': INK2,
    'figure.facecolor': SURF, 'axes.facecolor': SURF, 'savefig.facecolor': SURF,
    'lines.solid_capstyle': 'round', 'lines.solid_joinstyle': 'round',
})

def fmt(v, dec=1):
    return f'{v:.{dec}f}'.replace('.', ',')

def _suptitle(fig, title, subtitle=None):
    H = fig.get_figheight()
    fig.text(0.012, 1 - 0.12 / H, title, ha='left', va='top', fontsize=13, fontweight='bold', color=INK)
    if subtitle:
        fig.text(0.012, 1 - 0.42 / H, subtitle, ha='left', va='top', fontsize=8.5, color=INK2)

def _top(fig, inches=0.95):
    return 1 - inches / fig.get_figheight()

def _save(fig, path):
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    return path

def _label_point(ax, x, y, text, color, above=True, dx=0):
    ax.scatter([x], [y], s=26, color=color, zorder=5, edgecolors=SURF, linewidths=1.5)
    ax.annotate(text, (x, y), xytext=(dx, 7 if above else -7), textcoords='offset points',
                ha='center', va='bottom' if above else 'top', fontsize=7.5, color=INK, fontweight='medium')

def _end_label(ax, x, y, text, dy=0):
    ax.annotate(text, (x, y), xytext=(5, dy), textcoords='offset points', ha='left', va='center',
                fontsize=7.5, color=INK2)

def _spread_labels(ax, ends, min_pts=10):
    """Etiquetes al final de cada línia; si s'encavalquen, es separen en vertical (en punts)."""
    ends = sorted(ends, key=lambda e: e[1])
    ax.figure.canvas.draw()
    to_px = ax.transData.transform
    ys = [to_px((e[0], e[1]))[1] for e in ends]
    adj = ys[:]
    px = min_pts * ax.figure.dpi / 72
    for i in range(1, len(adj)):
        if adj[i] - adj[i - 1] < px:
            adj[i] = adj[i - 1] + px
    for e, y0, y1 in zip(ends, ys, adj):
        _end_label(ax, e[0], e[1], e[2], dy=(y1 - y0) * 72 / ax.figure.dpi)

def _legend_keys(ax, items, loc='lower right', ncol=4):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    h = []
    for kind, color, label in items:
        if kind == 'line':
            h.append(Line2D([0], [0], color=color, lw=2, label=label))
        else:
            h.append(Patch(facecolor=color, edgecolor='none', label=label, alpha=0.9 if kind == 'bar' else 0.18))
    ax.legend(handles=h, loc=loc, ncol=ncol, handlelength=1.6, columnspacing=1.2, borderaxespad=0.1,
              bbox_to_anchor=(1.0, 1.0) if loc == 'lower right' else None)

# ─── 1. Full mensual: 4 panells diaris ───────────────────────────────────────
def month_figure(d, title, path):
    """d: DataFrame diari d'un mes (index = data)."""
    x = d.index
    fig, axs = plt.subplots(4, 1, figsize=(9.2, 10.2), sharex=True,
                            gridspec_kw={'height_ratios': [1.35, 1, 1, 1], 'hspace': 0.42})
    fig.subplots_adjust(left=0.075, right=0.955, top=_top(fig), bottom=0.05)
    _suptitle(fig, title, 'Dades diàries · Estació de Riudoms (Davis Vantage Vue) · en negreta, els extrems del mes')

    ax = axs[0]
    ax.set_title('Temperatura (ºC)')
    ax.fill_between(x, d.tmin, d.tmax, color=GRAY, alpha=0.08, lw=0)
    ax.plot(x, d.tmax, color=RED, lw=1.8)
    ax.plot(x, d.tmin, color=BLUE, lw=1.8)
    ax.plot(x, d.tmed, color=GRAY, lw=1.1)
    _legend_keys(ax, [('line', RED, 'Tmàx'), ('line', GRAY, 'Tmitjana'), ('line', BLUE, 'Tmín')])
    if d.tmax.notna().any():
        i = d.tmax.idxmax(); _label_point(ax, i, d.tmax[i], f'{fmt(d.tmax[i])} ºC', RED, True)
    if d.tmin.notna().any():
        i = d.tmin.idxmin(); _label_point(ax, i, d.tmin[i], f'{fmt(d.tmin[i])} ºC', BLUE, False)
    lo, hi = np.nanmin(d[['tmin', 'tmax']].values) if d.tmin.notna().any() else 0, np.nanmax(d[['tmin', 'tmax']].values) if d.tmax.notna().any() else 30
    ax.set_ylim(lo - 3, hi + 5)

    ax = axs[1]
    ax.set_title('Precipitació (mm)')
    ax.bar(x, d.prec.fillna(0), width=0.62, color=BLUE, lw=0)
    tot = d.prec.sum(min_count=1)
    if d.prec.notna().any() and d.prec.max() > 0:
        i = d.prec.idxmax()
        ax.annotate(f'{fmt(d.prec[i])} mm', (i, d.prec[i]), xytext=(0, 4), textcoords='offset points',
                    ha='center', fontsize=7.5, color=INK, fontweight='medium')
        ax.set_ylim(0, d.prec.max() * 1.25)
    else:
        ax.set_ylim(0, 5)
    ax.text(1, 1.02, f'Total del mes: {fmt(tot) if pd.notna(tot) else "—"} mm', transform=ax.transAxes,
            ha='right', va='bottom', fontsize=8, color=INK2)

    ax = axs[2]
    ax.set_title('Vent (km/h)')
    ax.bar(x, d.ratxa, width=0.62, color=VIOLET, lw=0, alpha=0.85)
    ax.plot(x, d.vel_mitjana, color=INK, lw=1.4)
    _legend_keys(ax, [('bar', VIOLET, 'Ratxa màxima'), ('line', INK, 'Velocitat mitjana')])
    if d.ratxa.notna().any():
        i = d.ratxa.idxmax()
        ax.annotate(f'{fmt(d.ratxa[i])} km/h', (i, d.ratxa[i]), xytext=(0, 4), textcoords='offset points',
                    ha='center', fontsize=7.5, color=INK, fontweight='medium')
        ax.set_ylim(0, d.ratxa.max() * 1.35)

    ax = axs[3]
    ax.set_title('Pressió atmosfèrica (hPa)')
    ax.fill_between(x, d.pmin, d.pmax, color=GREEN, alpha=0.12, lw=0)
    ax.plot(x, d.pmax, color=GREEN, lw=1.6)
    ax.plot(x, d.pmin, color=GREEN, lw=1.0, alpha=0.6)
    _legend_keys(ax, [('line', GREEN, 'Màxima'), ('area', GREEN, 'Oscil·lació diària')])
    if d.pmax.notna().any():
        i = d.pmax.idxmax(); _label_point(ax, i, d.pmax[i], f'{fmt(d.pmax[i])}', GREEN, True)
        j = d.pmin.idxmin(); _label_point(ax, j, d.pmin[j], f'{fmt(d.pmin[j])}', GREEN, False)
        ax.set_ylim(d.pmin.min() - 6, d.pmax.max() + 7)

    axs[-1].xaxis.set_major_locator(mdates.DayLocator(bymonthday=[1, 5, 10, 15, 20, 25, 30]))
    axs[-1].xaxis.set_major_formatter(mdates.DateFormatter('%-d'))
    axs[-1].set_xlim(x.min() - pd.Timedelta(hours=18), x.max() + pd.Timedelta(hours=18))
    return _save(fig, path)

# ─── 2. Resum mensual: temperatura + precipitació (dos panells) ──────────────
def monthly_overview(m, title, subtitle, path):
    """m: DataFrame mensual amb columnes tmed, tmax_mean, tmin_mean, tmax_abs, tmin_abs, prec; index = Period[M]."""
    n = len(m)
    xs = np.arange(n)
    labels = [f'{MESOS_C[p.month-1]}\n{str(p.year)[2:]}' if (p.month == 1 or i == 0) else MESOS_C[p.month-1]
              for i, p in enumerate(m.index)]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10.5, 6.6), sharex=True,
                                 gridspec_kw={'height_ratios': [1.5, 1], 'hspace': 0.28})
    fig.subplots_adjust(left=0.065, right=0.93, top=_top(fig), bottom=0.1)
    _suptitle(fig, title, subtitle)
    a1.set_title('Temperatura (ºC)')
    a1.fill_between(xs, m.tmin_abs, m.tmax_abs, color=GRAY, alpha=0.08, lw=0)
    a1.plot(xs, m.tmax_mean, color=RED, lw=2, marker='o', ms=4, mec=SURF, mew=1.2)
    a1.plot(xs, m.tmed, color=GRAY, lw=1.3)
    a1.plot(xs, m.tmin_mean, color=BLUE, lw=2, marker='o', ms=4, mec=SURF, mew=1.2)
    a1.plot(xs, m.tmax_abs, color=RED, lw=0.8, alpha=0.5)
    a1.plot(xs, m.tmin_abs, color=BLUE, lw=0.8, alpha=0.5)
    _legend_keys(a1, [('line', RED, 'Mitjana de les màximes'), ('line', GRAY, 'Tmitjana'),
                      ('line', BLUE, 'Mitjana de les mínimes'), ('area', GRAY, 'Interval absolut (màx–mín)')], ncol=4)
    if m.tmax_abs.notna().any():
        i = int(np.nanargmax(m.tmax_abs.values)); _label_point(a1, i, m.tmax_abs.iloc[i], f'{fmt(m.tmax_abs.iloc[i])} ºC', RED, True)
        j = int(np.nanargmin(m.tmin_abs.values)); _label_point(a1, j, m.tmin_abs.iloc[j], f'{fmt(m.tmin_abs.iloc[j])} ºC', BLUE, False)
        a1.set_ylim(np.nanmin(m.tmin_abs) - 5, np.nanmax(m.tmax_abs) + 8)
    a2.set_title('Precipitació mensual (mm)')
    a2.bar(xs, m.prec.fillna(0), width=0.55, color=BLUE, lw=0)
    if m.prec.notna().any() and m.prec.max() > 0:
        i = int(np.nanargmax(m.prec.values))
        a2.annotate(f'{fmt(m.prec.iloc[i])} mm', (i, m.prec.iloc[i]), xytext=(0, 4), textcoords='offset points',
                    ha='center', fontsize=7.5, color=INK, fontweight='medium')
        a2.set_ylim(0, m.prec.max() * 1.22)
    for i, p in enumerate(m.index):
        if p.month == 1 and i > 0:
            for a in (a1, a2):
                a.axvline(i - 0.5, color='#bdbdbd', lw=0.8, zorder=0)
    a2.set_xticks(xs); a2.set_xticklabels(labels)
    a2.set_xlim(-0.6, n - 0.4)
    return _save(fig, path)

# ─── 3. Temperatures diàries d'un període ────────────────────────────────────
def daily_temperature(d, title, subtitle, path):
    fig, ax = plt.subplots(figsize=(10.5, 4.2))
    fig.subplots_adjust(left=0.06, right=0.97, top=_top(fig), bottom=0.12)
    _suptitle(fig, title, subtitle)
    x = d.index
    ax.fill_between(x, d.tmin, d.tmax, color=GRAY, alpha=0.08, lw=0)
    ax.plot(x, d.tmax, color=RED, lw=1.0)
    ax.plot(x, d.tmin, color=BLUE, lw=1.0)
    roll = d.tmed.rolling(15, center=True, min_periods=8).mean()
    ax.plot(x, roll, color=INK, lw=1.6)
    _legend_keys(ax, [('line', RED, 'Tmàx'), ('line', BLUE, 'Tmín'), ('line', INK, 'Tmitjana (mitjana mòbil 15 dies)')])
    if d.tmax.notna().any():
        i = d.tmax.idxmax(); _label_point(ax, i, d.tmax[i], f'{fmt(d.tmax[i])} ºC · {i:%d/%m/%y}', RED, True)
        j = d.tmin.idxmin(); _label_point(ax, j, d.tmin[j], f'{fmt(d.tmin[j])} ºC · {j:%d/%m/%y}', BLUE, False)
        ax.set_ylim(d.tmin.min() - 5, d.tmax.max() + 6)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: (lambda t: f'{MESOS_C[t.month-1]}' + (f'\n{t.year}' if t.month == 1 else ''))(mdates.num2date(v))))
    ax.set_xlim(x.min(), x.max())
    return _save(fig, path)

# ─── 4. Precipitació acumulada per any ───────────────────────────────────────
def _year_colors(years):
    if len(years) <= 3:
        return {y: YEAR_COLORS[i] for i, y in enumerate(years)}
    c = {y: '#c4c4c4' for y in years}
    c[years[-1]] = BLUE; c[years[-2]] = ORANGE
    return c

def cumulative_precip(d, path):
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    fig.subplots_adjust(left=0.06, right=0.9, top=_top(fig), bottom=0.12)
    _suptitle(fig, 'Precipitació acumulada al llarg de l\'any', 'mm acumulats des de l\'1 de gener (2025: la sèrie comença l\'1 de juliol)')
    years = sorted(d.index.year.unique())
    cols = _year_colors(years)
    for y in years:
        s = d.prec[d.index.year == y]
        if s.notna().sum() == 0: continue
        c = s.fillna(0).cumsum()
        doy = s.index.dayofyear
        ax.plot(doy, c.values, color=cols[y], lw=2)
        _end_label(ax, doy[-1], c.values[-1], f'{y}: {fmt(c.values[-1], 0)} mm')
    starts = [pd.Timestamp(2001, m, 1).dayofyear for m in range(1, 13)]
    ax.set_xticks(starts); ax.set_xticklabels(MESOS_C)
    ax.set_xlim(1, 366); ax.set_ylim(0, None)
    return _save(fig, path)

# ─── 5. Comparació de Tmitjana mensual per anys ──────────────────────────────
def year_compare(d, path):
    fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.0))
    fig.subplots_adjust(left=0.06, right=0.9, top=_top(fig), bottom=0.12, wspace=0.32)
    _suptitle(fig, 'Comparació entre anys', 'Cada línia és un any natural; només mesos amb dades')
    years = sorted(d.index.year.unique())
    cols = _year_colors(years)
    for key, ax, ttl, agg, unit in [('tmed', axs[0], 'Temperatura mitjana mensual (ºC)', 'mean', 'ºC'),
                                     ('prec', axs[1], 'Precipitació mensual (mm)', 'sum', 'mm')]:
        ax.set_title(ttl)
        ends = []
        for y in years:
            s = d[key][d.index.year == y]
            g = s.groupby(s.index.month).agg(lambda v: v.mean() if agg == 'mean' else v.sum(min_count=1))
            g = g[s.groupby(s.index.month).count() > 0]
            if g.empty: continue
            ax.plot(g.index, g.values, color=cols[y], lw=2, marker='o', ms=4, mec=SURF, mew=1.2)
            ends.append([g.index[-1], g.values[-1], str(y)])
        _spread_labels(ax, ends)
        ax.set_xticks(range(1, 13)); ax.set_xticklabels([m[:3] for m in MESOS_C]); ax.set_xlim(0.6, 12.9)
    return _save(fig, path)

# ─── 6. Distribució per mesos (diagrames de caixa) ───────────────────────────
def monthly_boxplots(d, path):
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    fig.subplots_adjust(left=0.06, right=0.98, top=_top(fig), bottom=0.12)
    _suptitle(fig, 'Distribució de les temperatures diàries per mes',
              'Caixa = 50 % central dels dies (P25–P75) · línia = mediana · bigotis = P5–P95 · totes les dades disponibles')
    for key, color, off in [('tmax', RED, 0.18), ('tmin', BLUE, -0.18)]:
        data = [d[key][(d.index.month == m)].dropna().values for m in range(1, 13)]
        pos = [m + off for m in range(1, 13) if len(data[m-1])]
        dd = [x for x in data if len(x)]
        if not dd: continue
        bp = ax.boxplot(dd, positions=pos, widths=0.28, whis=(5, 95), showfliers=False, patch_artist=True,
                        medianprops=dict(color=INK, lw=1.4), whiskerprops=dict(color=color, lw=1),
                        capprops=dict(color=color, lw=1), boxprops=dict(lw=0))
        for b in bp['boxes']:
            b.set_facecolor(color); b.set_alpha(0.55)
    _legend_keys(ax, [('bar', RED, 'Tmàx'), ('bar', BLUE, 'Tmín')])
    ax.set_xticks(range(1, 13)); ax.set_xticklabels([m for m in MESOS_C]); ax.set_xlim(0.4, 12.6)
    ax.set_ylabel('ºC')
    return _save(fig, path)

# ─── 7. Mapa de calor del calendari ──────────────────────────────────────────
def calendar_heatmap(d, path):
    years = sorted(d.index.year.unique())
    fig, axs = plt.subplots(len(years), 1, figsize=(10.5, 1.0 + 2.35 * len(years)), squeeze=False)
    fig.subplots_adjust(left=0.06, right=0.9, top=_top(fig, 1.05), bottom=0.05, hspace=0.45)
    _suptitle(fig, 'Calendari de temperatures: Tmitjana de cada dia (ºC)', 'Blau = dies freds · gris = al voltant de 16 ºC · vermell = dies càlids · blanc = sense dades')
    cmap = LinearSegmentedColormap.from_list('div', [BLUE, '#efefef', RED])
    norm = TwoSlopeNorm(vmin=0, vcenter=16, vmax=32)
    im = None
    for ax, y in zip(axs[:, 0], years):
        grid = np.full((12, 31), np.nan)
        s = d.tmed[d.index.year == y]
        for t, v in s.items():
            grid[t.month - 1, t.day - 1] = v
        im = ax.imshow(grid, aspect='auto', cmap=cmap, norm=norm, interpolation='nearest')
        ax.set_title(str(y)); ax.grid(False)
        ax.set_yticks(range(12)); ax.set_yticklabels(MESOS_C, fontsize=7)
        ax.set_xticks(range(0, 31, 5)); ax.set_xticklabels(range(1, 32, 5), fontsize=7)
        for sp in ax.spines.values(): sp.set_visible(False)
    cax = fig.add_axes([0.915, 0.12, 0.012, 0.6])
    cb = fig.colorbar(im, cax=cax); cb.outline.set_visible(False); cb.ax.tick_params(labelsize=7, colors=INK2)
    return _save(fig, path)

# ─── 8. Vent: rosa de direccions dominants + ratxes ──────────────────────────
CARD = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSO', 'SO', 'OSO', 'O', 'ONO', 'NO', 'NNO']

def wind_figure(d, path):
    fig = plt.figure(figsize=(10.5, 4.6))
    _suptitle(fig, 'Vent', 'Esquerra: % de dies segons la direcció dominant · dreta: nombre de dies per interval de ratxa màxima')
    ax = fig.add_axes([0.05, 0.04, 0.36, 0.66], projection='polar')
    s = d.dir_dominant.dropna().astype(str).str.strip().str.upper()
    s = s[s.isin(CARD)]
    cnt = s.value_counts().reindex(CARD, fill_value=0)
    pct = cnt / max(cnt.sum(), 1) * 100
    theta = np.deg2rad(np.arange(16) * 22.5)
    ax.set_theta_zero_location('N'); ax.set_theta_direction(-1)
    ax.bar(theta, pct.values, width=np.deg2rad(22.5) * 0.82, color=VIOLET, alpha=0.85, lw=0)
    ax.set_xticks(theta); ax.set_xticklabels(CARD, fontsize=7.5, color=INK2)
    ax.set_yticklabels([]); ax.grid(color=GRID, lw=0.6); ax.spines['polar'].set_visible(False)
    if cnt.sum():
        k = int(np.argmax(pct.values))
        ax.set_title(f'Direcció dominant més freqüent: {CARD[k]} ({fmt(pct.values[k], 0)} % dels dies)', pad=16, fontsize=9.5)
    ax2 = fig.add_axes([0.53, 0.14, 0.44, 0.64])
    bins = [0, 20, 30, 40, 50, 60, 70, 80, 90, 200]
    labs = ['<20', '20–30', '30–40', '40–50', '50–60', '60–70', '70–80', '80–90', '≥90']
    h = pd.cut(d.ratxa.dropna(), bins=bins, right=False, labels=labs).value_counts().reindex(labs, fill_value=0)
    ax2.bar(range(len(labs)), h.values, width=0.6, color=VIOLET, lw=0)
    for i, v in enumerate(h.values):
        if v: ax2.annotate(str(v), (i, v), xytext=(0, 3), textcoords='offset points', ha='center', fontsize=7.5, color=INK2)
    ax2.set_xticks(range(len(labs))); ax2.set_xticklabels(labs); ax2.set_xlabel('Ratxa màxima diària (km/h)')
    ax2.set_title('Dies per ratxa màxima')
    return _save(fig, path)

# ─── 9. Pressió diària ───────────────────────────────────────────────────────
def pressure_daily(d, path):
    fig, ax = plt.subplots(figsize=(10.5, 3.8))
    fig.subplots_adjust(left=0.06, right=0.97, top=_top(fig), bottom=0.12)
    _suptitle(fig, 'Pressió atmosfèrica diària (hPa)', 'Franja = entre la mínima i la màxima de cada dia · línia de referència a 1013 hPa (atmosfera estàndard)')
    x = d.index
    ax.fill_between(x, d.pmin, d.pmax, color=GREEN, alpha=0.18, lw=0)
    ax.plot(x, (d.pmax + d.pmin) / 2, color=GREEN, lw=1.1)
    ax.axhline(1013.25, color=INK2, lw=1.2, ls=(0, (6, 4)))
    ax.annotate('1013 hPa', (x.min(), 1013.25), xytext=(4, 0), textcoords='offset points', ha='left', va='center', fontsize=7, color=INK2,
                bbox=dict(boxstyle='square,pad=0.2', fc=SURF, ec='none'))
    if d.pmax.notna().any():
        i = d.pmax.idxmax(); _label_point(ax, i, d.pmax[i], f'{fmt(d.pmax[i])} · {i:%d/%m/%y}', GREEN, True)
        j = d.pmin.idxmin(); _label_point(ax, j, d.pmin[j], f'{fmt(d.pmin[j])} · {j:%d/%m/%y}', GREEN, False)
        ax.set_ylim(d.pmin.min() - 8, d.pmax.max() + 8)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: (lambda t: f'{MESOS_C[t.month-1]}' + (f'\n{t.year}' if t.month == 1 else ''))(mdates.num2date(v))))
    ax.set_xlim(x.min(), x.max())
    return _save(fig, path)
