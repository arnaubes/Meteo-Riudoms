#!/usr/bin/env python3
"""
Genera el llibre Excel professional de l'Estació Meteorològica de Riudoms.

Fonts:
  data/estacio/serie_base.csv      sèrie històrica original (01/07/2025 – 17/07/2026)
  data/estacio/diari/*.json        resums diaris de WeatherLink (des del 18/07/2026)

Ús:
  python tools/excel/build_excel.py SORTIDA.xlsx [--repo CAMI] [--avui AAAA-MM-DD]

Després cal recalcular (LibreOffice) perquè les fórmules tinguin valors desats.
"""
import argparse, csv, json, glob, os, datetime as dt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule, CellIsRule, FormulaRule
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.utils import get_column_letter as L
from openpyxl.comments import Comment

# ─── Estil ────────────────────────────────────────────────────────────────────
FONT = 'Arial'
NAVY, INK, MUTED, LINE = '1F3864', '262626', '7F7F7F', 'D9D9D9'
C_T, C_H, C_P, C_V, C_B, C_S = 'C0392B', '2E8B57', '2E75B6', 'B7950B', '5D6D7E', 'AF601A'
F_T, F_H, F_P, F_V, F_B, F_S = 'FBE5E1', 'E2EFDA', 'DDEBF7', 'FFF2CC', 'EDEDED', 'FAE5D3'
WHITE = 'FFFFFF'

def f(bold=False, size=10, color=INK, italic=False):
    return Font(name=FONT, bold=bold, size=size, color=color, italic=italic)
def fill(c):
    return PatternFill('solid', start_color=c, end_color=c)
thin = Side(style='thin', color=LINE)
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
BOTTOM = Border(bottom=Side(style='medium', color=NAVY))
CENTER = Alignment(horizontal='center', vertical='center', wrap_text=True)
LEFT = Alignment(horizontal='left', vertical='center', wrap_text=True)

MESOS = ['Gener','Febrer','Març','Abril','Maig','Juny','Juliol','Agost','Setembre','Octubre','Novembre','Desembre']
ABR = ['GEN','FEB','MAR','ABR','MAI','JUN','JUL','AGO','SET','OCT','NOV','DES']
FIELDS = ['tmax','tmin','tmed','hrmax','hrmin','prec','int_max','ratxa','vel_mitjana',
          'dir_ratxa','dir_dominant','pmax','pmin','thw_max','thw_min']

# ─── Dades ────────────────────────────────────────────────────────────────────
def num(v):
    if v in (None, ''): return None
    try:
        x = float(v)
        return int(x) if x.is_integer() and abs(x) > 50 else x
    except ValueError:
        return v.strip()

def load(repo):
    rows = {}
    with open(os.path.join(repo, 'data/estacio/serie_base.csv'), encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            d = dt.date.fromisoformat(r['data'])
            rows[d] = {k: num(r[k]) for k in FIELDS}
            rows[d]['font'] = 'Excel original' if any(rows[d][k] is not None for k in FIELDS) else ''
    base_last = max(rows)
    for p in sorted(glob.glob(os.path.join(repo, 'data/estacio/diari/*.json'))):
        j = json.load(open(p, encoding='utf-8'))
        d = dt.date.fromisoformat(j['data'])
        if d <= base_last and rows.get(d, {}).get('font'):
            continue                      # la sèrie original té prioritat
        rows[d] = {k: j.get(k) for k in FIELDS}
        q = j.get('_qualitat', {})
        rows[d]['font'] = 'WeatherLink API' + ('' if q.get('complet', True) else ' (dia incomplet)')
    # dies naturals continus (els buits queden en blanc)
    with_data = [d for d, r in rows.items() if r['font']]
    first, last = min(rows), max(with_data)
    out, d = [], first
    while d <= last:
        r = rows.get(d) or {k: None for k in FIELDS}
        r.setdefault('font', '')
        out.append((d, r))
        d += dt.timedelta(days=1)
    return out

# ─── Utilitats de full ────────────────────────────────────────────────────────
def title(ws, text, sub=None, width_cols=12, row=1):
    ws.cell(row, 1, text).font = f(True, 16, NAVY)
    ws.row_dimensions[row].height = 26
    if sub:
        ws.cell(row + 1, 1, sub).font = f(False, 9, MUTED, italic=True)
    for c in range(1, width_cols + 1):
        ws.cell(row, c).border = BOTTOM

def header(ws, row, col, labels, color=NAVY, height=30):
    for i, lab in enumerate(labels):
        c = ws.cell(row, col + i, lab)
        c.font = f(True, 9, WHITE); c.fill = fill(color); c.alignment = CENTER; c.border = BOX
    ws.row_dimensions[row].height = height

def style_cell(c, fmt=None, bold=False, color=INK, bg=None, align=CENTER):
    c.font = f(bold, 10, color); c.alignment = align; c.border = BOX
    if fmt: c.number_format = fmt
    if bg: c.fill = fill(bg)

def widths(ws, w):
    for k, v in w.items(): ws.column_dimensions[k].width = v

def nav(ws, row=1, col=None):
    col = col or 14
    c = ws.cell(row, col, '← Portada')
    c.hyperlink = "#'Portada'!A1"; c.font = Font(name=FONT, size=9, color=C_P, underline='single')

def chart_base(ch, title_txt, ytitle=None, w=17, h=7.5):
    ch.title = title_txt
    ch.width, ch.height = w, h
    ch.roundedCorners = False
    ch.legend.position = 'b'; ch.legend.overlay = False
    if ytitle: ch.y_axis.title = ytitle
    ch.x_axis.delete = False; ch.y_axis.delete = False
    ch.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill='E7E6E6'))
    return ch

def color_series(s, color, line=True, width=19050, dash=None):
    if line:
        s.graphicalProperties.line.solidFill = color
        s.graphicalProperties.line.width = width
        if dash: s.graphicalProperties.line.dashStyle = dash
        s.smooth = False
    else:
        s.graphicalProperties.solidFill = color
        s.graphicalProperties.line.solidFill = color

# ─── Sèrie diària ─────────────────────────────────────────────────────────────
SD = "'Sèrie diària'"
COLS = [  # (lletra, capçalera, camp o fórmula, format, grup)
    ('A', 'Data', 'data', 'dd/mm/yyyy', None),
    ('B', 'Any', '=YEAR(A{r})', '0', None),
    ('C', 'Mes', '=MONTH(A{r})', '0', None),
    ('D', 'Clau mes', '=B{r}*100+C{r}', '0', None),
    ('E', 'Tmàx\n(ºC)', 'tmax', '0.0', F_T),
    ('F', 'Tmín\n(ºC)', 'tmin', '0.0', F_T),
    ('G', 'Tmitjana\n(ºC)', 'tmed', '0.0', F_T),
    ('H', 'HR màx\n(%)', 'hrmax', '0', F_H),
    ('I', 'HR mín\n(%)', 'hrmin', '0', F_H),
    ('J', 'Precip.\n(mm)', 'prec', '0.0', F_P),
    ('K', 'Int. màx\n(mm/h)', 'int_max', '0.0', F_P),
    ('L', 'Ratxa màx\n(km/h)', 'ratxa', '0.0', F_V),
    ('M', 'Vel. mitjana\n(km/h)', 'vel_mitjana', '0.0', F_V),
    ('N', 'Dir. ratxa\n(º / punt)', 'dir_ratxa', '0', F_V),
    ('O', 'Dir.\ndominant', 'dir_dominant', '@', F_V),
    ('P', 'hPa màx', 'pmax', '0.0', F_B),
    ('Q', 'hPa mín', 'pmin', '0.0', F_B),
    ('R', 'THW màx\n(ºC)', 'thw_max', '0.0', F_S),
    ('S', 'THW mín\n(ºC)', 'thw_min', '0.0', F_S),
    ('T', 'Amplitud\n(ºC)', '=IF(OR(E{r}="",F{r}=""),"",E{r}-F{r})', '0.0', F_T),
    ('U', 'Dies seguits\nsense pluja', '=IF(J{r}="","",IF(J{r}>0,0,N(V{p})+1))', '0', F_P),
    ('V', '_sec', '=IF(U{r}="",0,U{r})', '0', None),
    ('W', 'Dies seguits\n≥30 ºC', '=IF(E{r}="","",IF(E{r}>=30,N(X{p})+1,0))', '0', F_T),
    ('X', '_cal', '=IF(W{r}="",0,W{r})', '0', None),
    ('Y', 'Font', 'font', '@', None),
]
# Columnes auxiliars de desempat (valor + fila·1e-7) per als TOP 10
TB = {'E': 'Z', 'F': 'AA', 'G': 'AB', 'J': 'AC', 'K': 'AD', 'L': 'AE', 'P': 'AF', 'Q': 'AG', 'R': 'AH', 'S': 'AI', 'T': 'AJ'}

def build_serie(wb, data):
    ws = wb.create_sheet('Sèrie diària')
    first, last = 5, 4 + len(data)
    title(ws, 'SÈRIE DIÀRIA · Base de dades de l\'estació', None, 25)
    ws['A2'] = ('Una fila per dia natural. Les cel·les en blanc són dies sense registre. '
                'Tots els resums, rècords, rànquings i gràfics del llibre es calculen a partir d\'aquest full.')
    ws['A2'].font = f(False, 9, MUTED, True)
    nav(ws, 1, 25)
    header(ws, 4, 1, [c[1] for c in COLS], height=42)
    for col, tb in TB.items():
        ws[f'{tb}4'] = f'_tb {col}'; ws[f'{tb}4'].font = f(False, 8, MUTED)
    for i, (d, r) in enumerate(data):
        row = first + i
        for letter, _, src, fmt, bg in COLS:
            c = ws[f'{letter}{row}']
            if src == 'data': c.value = d
            elif src.startswith('='): c.value = src.format(r=row, p=row - 1)
            else: c.value = r.get(src)
            c.number_format = fmt
            c.font = f(False, 9, MUTED if letter in 'BCDY' else INK)
            c.alignment = Alignment(horizontal='center')
            if bg: c.fill = fill(bg)
        for col, tb in TB.items():
            cond = f'AND(ISNUMBER({col}{row}),{col}{row}>0)' if col in 'JK' else f'ISNUMBER({col}{row})'
            ws[f'{tb}{row}'] = f'=IF({cond},{col}{row}+ROW()*0.0000001,"")'
    ws.freeze_panes = 'B5'
    ws.auto_filter.ref = f'A4:Y{last}'
    widths(ws, {'A': 11.5, 'B': 6, 'C': 5, 'D': 8, 'Y': 22})
    for c in 'EFGHIJKLMNOPQRSTUW': ws.column_dimensions[c].width = 9.5
    for c in ['V', 'X'] + list(TB.values()):
        ws.column_dimensions[c].hidden = True
    for c in 'BCD': ws.column_dimensions[c].outlineLevel = 1
    # Format condicional
    ws.conditional_formatting.add(f'E{first}:E{last}', ColorScaleRule(start_type='num', start_value=5, start_color='5B9BD5', mid_type='num', mid_value=22, mid_color='FFFFFF', end_type='num', end_value=38, end_color='E74C3C'))
    ws.conditional_formatting.add(f'F{first}:F{last}', ColorScaleRule(start_type='num', start_value=-2, start_color='5B9BD5', mid_type='num', mid_value=12, mid_color='FFFFFF', end_type='num', end_value=24, end_color='E74C3C'))
    ws.conditional_formatting.add(f'J{first}:J{last}', DataBarRule(start_type='num', start_value=0, end_type='max', color='5B9BD5', showValue=True))
    ws.conditional_formatting.add(f'L{first}:L{last}', CellIsRule(operator='greaterThanOrEqual', formula=['60'], font=Font(name=FONT, bold=True, color='C0392B')))
    ws.sheet_properties.tabColor = NAVY
    ws.sheet_view.zoomScale = 90
    return first, last

# ─── Resum mensual ───────────────────────────────────────────────────────────
def rng(col, a, b): return f"{SD}!${col}${a}:${col}${b}"

def build_mensual(wb, months, a, b):
    ws = wb.create_sheet('Resum mensual')
    title(ws, 'RESUM MENSUAL', 'Estadístiques de cada mes calculades amb fórmules a partir de la Sèrie diària. "—" = sense dades d\'aquesta variable.', 24)
    nav(ws, 1, 24)
    heads = ['Mes', 'Clau', 'Dies amb\ndades', 'Cobertura', 'Tmitjana\n(ºC)', 'Mitjana\nTmàx', 'Mitjana\nTmín',
             'Tmàx\nabsoluta', 'Tmín\nabsoluta', 'Precip.\ntotal (mm)', 'Dies de\npluja', 'Precip. màx\n1 dia (mm)',
             'Ratxa màx\n(km/h)', 'Vel. mitjana\n(km/h)', 'HR mitjana\n(%)', 'hPa\nmàx', 'hPa\nmín',
             'Dies\n≥30 ºC', 'Nits trop.\n≥20 ºC', 'Dies de\ngelada', 'Δ Tmitjana vs\nany anterior', 'Δ Precip. vs\nany anterior', 'Tb Tmed', 'Tb Prec']
    header(ws, 4, 1, heads, height=44)
    K = rng('D', a, b)
    def cnt(col, r): return f'COUNTIFS({K},$B{r},{rng(col,a,b)},"<>")'
    def guard(col, r, expr): return f'=IF({cnt(col,r)}=0,"—",{expr})'
    for i, (y, m) in enumerate(months):
        r = 5 + i
        dim = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days
        cells = {
            'A': f'{MESOS[m-1]} {y}', 'B': y * 100 + m,
            'C': f'=COUNTIFS({K},$B{r},{rng("E",a,b)},"<>")',
            'D': f'=C{r}/{dim}',
            'E': guard('G', r, f'AVERAGEIFS({rng("G",a,b)},{K},$B{r})'),
            'F': guard('E', r, f'AVERAGEIFS({rng("E",a,b)},{K},$B{r})'),
            'G': guard('F', r, f'AVERAGEIFS({rng("F",a,b)},{K},$B{r})'),
            'H': guard('E', r, f'_xlfn.MAXIFS({rng("E",a,b)},{K},$B{r})'),
            'I': guard('F', r, f'_xlfn.MINIFS({rng("F",a,b)},{K},$B{r})'),
            'J': guard('J', r, f'SUMIFS({rng("J",a,b)},{K},$B{r})'),
            'K': f'=COUNTIFS({K},$B{r},{rng("J",a,b)},">0")',
            'L': guard('J', r, f'_xlfn.MAXIFS({rng("J",a,b)},{K},$B{r})'),
            'M': guard('L', r, f'_xlfn.MAXIFS({rng("L",a,b)},{K},$B{r})'),
            'N': guard('M', r, f'AVERAGEIFS({rng("M",a,b)},{K},$B{r})'),
            'O': f'=IF({cnt("H",r)}+{cnt("I",r)}=0,"—",(SUMIFS({rng("H",a,b)},{K},$B{r})+SUMIFS({rng("I",a,b)},{K},$B{r}))/({cnt("H",r)}+{cnt("I",r)}))',
            'P': guard('P', r, f'_xlfn.MAXIFS({rng("P",a,b)},{K},$B{r})'),
            'Q': guard('Q', r, f'_xlfn.MINIFS({rng("Q",a,b)},{K},$B{r})'),
            'R': f'=COUNTIFS({K},$B{r},{rng("E",a,b)},">=30")',
            'S': f'=COUNTIFS({K},$B{r},{rng("F",a,b)},">=20")',
            'T': f'=COUNTIFS({K},$B{r},{rng("F",a,b)},"<=0")',
            'U': f'=IFERROR(E{r}-INDEX($E$5:$E${4+len(months)},MATCH(B{r}-100,$B$5:$B${4+len(months)},0)),"")',
            'V': f'=IFERROR(J{r}-INDEX($J$5:$J${4+len(months)},MATCH(B{r}-100,$B$5:$B${4+len(months)},0)),"")',
            'W': f'=IF(ISNUMBER(E{r}),E{r}+ROW()*0.0000001,"")',
            'X': f'=IF(ISNUMBER(J{r}),J{r}+ROW()*0.0000001,"")',
        }
        fmts = {'B': '0', 'C': '0', 'D': '0%', 'K': '0', 'O': '0', 'R': '0', 'S': '0', 'T': '0', 'U': '+0.0;-0.0;0.0', 'V': '+0.0;-0.0;0.0'}
        for col, v in cells.items():
            c = ws[f'{col}{r}']; c.value = v
            style_cell(c, fmts.get(col, '0.0'), bold=(col == 'A'), align=LEFT if col == 'A' else CENTER)
            if i % 2: c.fill = fill('F7F9FC')
    last = 4 + len(months)
    for c in 'BWX': ws.column_dimensions[c].hidden = True
    widths(ws, {'A': 16})
    for i in range(3, 23): ws.column_dimensions[L(i)].width = 10.5
    ws.freeze_panes = 'C5'
    ws.conditional_formatting.add(f'E5:E{last}', ColorScaleRule(start_type='min', start_color='9DC3E6', mid_type='percentile', mid_value=50, mid_color='FFFFFF', end_type='max', end_color='F4B183'))
    ws.conditional_formatting.add(f'J5:J{last}', DataBarRule(start_type='num', start_value=0, end_type='max', color='5B9BD5', showValue=True))
    ws.conditional_formatting.add(f'D5:D{last}', CellIsRule(operator='lessThan', formula=['0.9'], font=Font(name=FONT, color='C0392B', bold=True)))
    ws.conditional_formatting.add(f'U5:U{last}', CellIsRule(operator='greaterThan', formula=['0'], font=Font(name=FONT, color='C0392B')))
    ws.conditional_formatting.add(f'U5:U{last}', CellIsRule(operator='lessThan', formula=['0'], font=Font(name=FONT, color='2E75B6')))
    n = last + 2
    ws.cell(n, 1, 'Notes').font = f(True, 10, NAVY)
    notes = ['Cobertura = dies amb dades de temperatura / dies del mes. En vermell, mesos amb menys del 90 % de dies registrats.',
             'Dies de pluja = dies amb precipitació > 0 mm. Dies de gelada = Tmín ≤ 0 ºC. Nits tropicals = Tmín ≥ 20 ºC.',
             'Δ vs any anterior = diferència amb el mateix mes de l\'any anterior (només quan hi ha dades dels dos anys).',
             'HR mitjana = mitjana de les humitats màximes i mínimes diàries.']
    for k, t in enumerate(notes):
        c = ws.cell(n + 1 + k, 1, '• ' + t); c.font = f(False, 9, MUTED)
    ws.sheet_properties.tabColor = C_P
    return last

# ─── Resum anual ─────────────────────────────────────────────────────────────
def build_anual(wb, years, a, b):
    ws = wb.create_sheet('Resum anual')
    title(ws, 'RESUM ANUAL', 'Any natural. El primer any (2025) comença l\'1 de juliol; l\'any en curs és parcial fins a l\'últim dia amb dades.', 17)
    nav(ws, 1, 17)
    heads = ['Any', 'Dies amb\ndades', 'Tmitjana\n(ºC)', 'Tmàx\nabsoluta', 'Data', 'Tmín\nabsoluta', 'Data',
             'Precip.\ntotal (mm)', 'Dies de\npluja', 'Ratxa màx\n(km/h)', 'Data', 'Dies\n≥30 ºC', 'Nits trop.\n≥20 ºC', 'Dies de\ngelada', 'hPa\nmàx', 'hPa\nmín']
    header(ws, 4, 1, heads, height=44)
    Y = rng('B', a, b); A = rng('A', a, b)
    def date_of(val, col, r):
        return f'=IFERROR(INDEX({A},MATCH(1,INDEX(({Y}=$A{r})*({rng(col,a,b)}={val}),0),0)),"")'
    for i, y in enumerate(years + ['TOTAL']):
        r = 5 + i
        tot = y == 'TOTAL'
        cond = '' if tot else f'{Y},$A{r}'
        def agg(fn, col):
            if tot: return {'AVG': f'AVERAGE({rng(col,a,b)})', 'MAX': f'MAX({rng(col,a,b)})', 'MIN': f'MIN({rng(col,a,b)})', 'SUM': f'SUM({rng(col,a,b)})'}[fn]
            return {'AVG': f'AVERAGEIFS({rng(col,a,b)},{cond})', 'MAX': f'_xlfn.MAXIFS({rng(col,a,b)},{cond})', 'MIN': f'_xlfn.MINIFS({rng(col,a,b)},{cond})', 'SUM': f'SUMIFS({rng(col,a,b)},{cond})'}[fn]
        def cif(col, crit):
            return f'COUNTIFS({rng(col,a,b)},"{crit}")' if tot else f'COUNTIFS({cond},{rng(col,a,b)},"{crit}")'
        def dt_(col, cell):
            if tot: return f'=IFERROR(INDEX({A},MATCH({cell},{rng(col,a,b)},0)),"")'
            return f'=IFERROR(INDEX({A},MATCH(1,INDEX(({Y}=$A{r})*({rng(col,a,b)}={cell}),0),0)),"")'
        cells = {
            'A': 'Tot el període' if tot else y,
            'B': f'={cif("E","<>")}',
            'C': f'={agg("AVG","G")}', 'D': f'={agg("MAX","E")}', 'E': dt_('E', f'D{r}'),
            'F': f'={agg("MIN","F")}', 'G': dt_('F', f'F{r}'),
            'H': f'={agg("SUM","J")}', 'I': f'={cif("J",">0")}',
            'J': f'={agg("MAX","L")}', 'K': dt_('L', f'J{r}'),
            'L': f'={cif("E",">=30")}', 'M': f'={cif("F",">=20")}', 'N': f'={cif("F","<=0")}',
            'O': f'={agg("MAX","P")}', 'P': f'={agg("MIN","Q")}',
        }
        fm = {'A': '0', 'B': '0', 'E': 'dd/mm/yyyy', 'G': 'dd/mm/yyyy', 'K': 'dd/mm/yyyy', 'I': '0', 'L': '0', 'M': '0', 'N': '0'}
        for col, v in cells.items():
            c = ws[f'{col}{r}']; c.value = v
            style_cell(c, fm.get(col, '0.0'), bold=(col == 'A' or tot), bg='EAF0F8' if tot else None)
    widths(ws, {'A': 14, 'E': 11, 'G': 11, 'K': 11})
    for c in 'BCDFHIJLMNOP': ws.column_dimensions[c].width = 10
    ws.sheet_properties.tabColor = C_P

# ─── Rècords ─────────────────────────────────────────────────────────────────
def build_records(wb, a, b):
    ws = wb.create_sheet('Rècords i extrems')
    title(ws, 'RÈCORDS I EXTREMS DE L\'ESTACIÓ', 'Valors extrems de tota la sèrie, amb el primer dia en què es van registrar. Es recalcula sol cada nit.', 8)
    nav(ws, 1, 8)
    header(ws, 4, 1, ['', 'Variable', 'Valor', 'Unitat', 'Data', 'Fa (dies)', 'Darrer dia', 'Nou rècord?'], height=30)
    A = rng('A', a, b)
    LASTROW = f'MATCH(MAX({A}),{A},0)'
    items = [
        ('🔥', 'Temperatura màxima més alta', 'MAX', 'E', 'ºC', C_T),
        ('❄️', 'Temperatura mínima més baixa', 'MIN', 'F', 'ºC', C_T),
        ('🌙', 'Mínima més alta (nit més càlida)', 'MAX', 'F', 'ºC', C_T),
        ('🧊', 'Màxima més baixa (dia més fred)', 'MIN', 'E', 'ºC', C_T),
        ('🌡️', 'Temperatura mitjana diària més alta', 'MAX', 'G', 'ºC', C_T),
        ('↕️', 'Amplitud tèrmica més gran', 'MAX', 'T', 'ºC', C_T),
        ('🌧️', 'Precipitació en un dia', 'MAX', 'J', 'mm', C_P),
        ('⛈️', 'Intensitat de pluja màxima', 'MAX', 'K', 'mm/h', C_P),
        ('💨', 'Ratxa de vent més forta', 'MAX', 'L', 'km/h', C_V),
        ('🥵', 'Sensació tèrmica (THW) més alta', 'MAX', 'R', 'ºC', C_S),
        ('🥶', 'Sensació tèrmica (THW) més baixa', 'MIN', 'S', 'ºC', C_S),
        ('⬆️', 'Pressió atmosfèrica més alta', 'MAX', 'P', 'hPa', C_B),
        ('⬇️', 'Pressió atmosfèrica més baixa', 'MIN', 'Q', 'hPa', C_B),
        ('💧', 'Humitat relativa més alta', 'MAX', 'H', '%', C_H),
        ('🏜️', 'Humitat relativa més baixa', 'MIN', 'I', '%', C_H),
    ]
    for i, (ic, name, fn, col, unit, colr) in enumerate(items):
        r = 5 + i
        R = rng(col, a, b)
        vals = [ic, name, f'=IF(COUNT({R})=0,"—",{fn}({R}))', unit,
                f'=IFERROR(INDEX({A},MATCH(C{r},{R},0)),"—")',
                f'=IFERROR(MAX({A})-E{r},"—")',
                f'=IFERROR(IF(INDEX({R},{LASTROW})="","—",INDEX({R},{LASTROW})),"—")',
                f'=IF(ISNUMBER(E{r}),IF(E{r}=MAX({A}),"★ NOU RÈCORD",""),"")']
        fm = [None, None, '0.0' if unit != '%' else '0', None, 'dd/mm/yyyy', '0', '0.0', None]
        for k, v in enumerate(vals):
            c = ws.cell(r, 1 + k, v)
            style_cell(c, fm[k], bold=k in (1, 2), color=colr if k == 2 else INK, align=LEFT if k == 1 else CENTER)
    r0 = 5 + len(items) + 1
    ws.cell(r0, 2, 'Ratxes i episodis').font = f(True, 11, NAVY)
    header(ws, r0 + 1, 1, ['', 'Episodi', 'Dies', '', 'Des de', 'Fins a', 'Actual', ''], height=24)
    eps = [('☀️', 'Dies seguits sense pluja (rècord)', 'U'), ('🔥', 'Dies seguits amb Tmàx ≥ 30 ºC (rècord)', 'W')]
    for k, (ic, name, col) in enumerate(eps):
        r = r0 + 2 + k
        R = rng(col, a, b)
        vals = [ic, name, f'=MAX({R})', 'dies', f'=IFERROR(F{r}-C{r}+1,"—")',
                f'=IFERROR(INDEX({A},MATCH(C{r},{R},0)),"—")', f'=IFERROR(INDEX({R},{LASTROW})+0,"—")', '']
        fm = [None, None, '0', None, 'dd/mm/yyyy', 'dd/mm/yyyy', '0', None]
        for j, v in enumerate(vals):
            c = ws.cell(r, 1 + j, v)
            style_cell(c, fm[j], bold=j in (1, 2), align=LEFT if j == 1 else CENTER)
    n = r0 + 5
    for t in ['• "Data" és el primer dia en què es va assolir el valor (si s\'ha repetit, el primer).',
              '• "Darrer dia" mostra el valor de l\'últim dia amb dades; "★ NOU RÈCORD" apareix si aquest dia ha establert el rècord.',
              '• La intensitat màxima i el THW només es registren en alguns mesos (vegeu Diccionari › Qualitat de les dades).']:
        ws.cell(n, 2, t).font = f(False, 9, MUTED); n += 1
    widths(ws, {'A': 5, 'B': 38, 'C': 11, 'D': 8, 'E': 13, 'F': 12, 'G': 11, 'H': 15})
    ws.conditional_formatting.add(f'H5:H{4+len(items)}', FormulaRule(formula=[f'H5<>""'], font=Font(name=FONT, bold=True, color=WHITE), fill=fill('C0392B')))
    ws.sheet_properties.tabColor = 'C0392B'

# ─── TOP 10 ──────────────────────────────────────────────────────────────────
def build_top(wb, a, b, months, mlast):
    ws = wb.create_sheet('TOP 10')
    title(ws, 'TOP 10 · RÀNQUINGS', 'Els deu dies més extrems de tota la sèrie i el rànquing de mesos. Es recalcula sol en afegir dies nous.', 16)
    nav(ws, 1, 16)
    A = rng('A', a, b)
    blocks = [
        ('🔥 Màximes més altes', 'E', 'LARGE', 'ºC', C_T), ('❄️ Mínimes més baixes', 'F', 'SMALL', 'ºC', C_T),
        ('🌙 Mínimes més altes', 'F', 'LARGE', 'ºC', C_T), ('🧊 Màximes més baixes', 'E', 'SMALL', 'ºC', C_T),
        ('🌧️ Precipitació diària', 'J', 'LARGE', 'mm', C_P), ('💨 Ratxes de vent', 'L', 'LARGE', 'km/h', C_V),
        ('↕️ Amplitud tèrmica', 'T', 'LARGE', 'ºC', C_T), ('⬇️ Pressions més baixes', 'Q', 'SMALL', 'hPa', C_B),
    ]
    def block(r, c, name, col, fn, unit, colr, cond_key=None):
        ws.cell(r, c, name).font = f(True, 11, colr)
        header(ws, r + 1, c, ['#', f'Valor ({unit})', 'Data'], color=colr, height=20)
        T = rng(TB[col], a, b)
        for k in range(1, 11):
            rr = r + 1 + k
            if cond_key:
                src = f'{fn}(IF({rng("D",a,b)}={cond_key},{T}),{k})'
                vc = ArrayFormula(f'{L(c+1)}{rr}', f'=IFERROR(ROUND({src},1),"—")')
                dc = ArrayFormula(f'{L(c+2)}{rr}', f'=IFERROR(INDEX({A},MATCH({src},{T},0)),"—")')
            else:
                src = f'{fn}({T},{k})'
                vc = f'=IFERROR(ROUND({src},1),"—")'
                dc = f'=IFERROR(INDEX({A},MATCH({src},{T},0)),"—")'
            for j, v in enumerate([k, vc, dc]):
                cell = ws.cell(rr, c + j, v)
                style_cell(cell, ['0', '0.0', 'dd/mm/yyyy'][j], bold=(j == 1 and k <= 3), bg='FFF8E1' if k == 1 else None)
    ws.cell(4, 1, '① TOP 10 HISTÒRIC · tots els dies de la sèrie').font = f(True, 12, NAVY)
    for i, (name, col, fn, unit, colr) in enumerate(blocks):
        r = 6 + (i // 4) * 14
        c = 1 + (i % 4) * 4
        block(r, c, name, col, fn, unit, colr)
    # ② Rànquing de mesos
    r2 = 6 + 2 * 14 + 1
    ws.cell(r2, 1, '② RÀNQUING DE MESOS').font = f(True, 12, NAVY)
    RM = "'Resum mensual'"
    for j, (name, tbcol, valcol, unit, colr) in enumerate([
            ('🌡️ Mesos més càlids (Tmitjana)', 'W', 'E', 'ºC', C_T), ('🌧️ Mesos més plujosos', 'X', 'J', 'mm', C_P)]):
        c = 1 + j * 4
        ws.cell(r2 + 2, c, name).font = f(True, 11, colr)
        header(ws, r2 + 3, c, ['#', f'Valor ({unit})', 'Mes'], color=colr, height=20)
        T = f'{RM}!${tbcol}$5:${tbcol}${mlast}'
        for k in range(1, min(10, len(months)) + 1):
            rr = r2 + 3 + k
            for jj, v in enumerate([k, f'=IFERROR(ROUND(LARGE({T},{k}),1),"—")',
                                    f'=IFERROR(INDEX({RM}!$A$5:$A${mlast},MATCH(LARGE({T},{k}),{T},0)),"—")']):
                style_cell(ws.cell(rr, c + jj, v), ['0', '0.0', '@'][jj], bold=(jj == 1 and k <= 3))
    # ③ Explorador mensual
    c3 = 9
    ws.cell(r2, c3, '③ EXPLORADOR MENSUAL').font = f(True, 12, NAVY)
    ws.cell(r2 + 1, c3, 'Tria un mes a la cel·la groga →').font = f(False, 9, MUTED, True)
    sel = ws.cell(r2 + 1, c3 + 3, f'{MESOS[months[-1][1]-1]} {months[-1][0]}')
    style_cell(sel, None, bold=True, bg='FFF2CC'); ws.merge_cells(start_row=r2 + 1, start_column=c3 + 3, end_row=r2 + 1, end_column=c3 + 5)
    dv = DataValidation(type='list', formula1=f"={RM}!$A$5:$A${mlast}", allow_blank=False)
    ws.add_data_validation(dv); dv.add(sel)
    key = ws.cell(r2 + 1, c3 + 7, f'=INDEX({RM}!$B$5:$B${mlast},MATCH({L(c3+3)}{r2+1},{RM}!$A$5:$A${mlast},0))')
    key.font = f(False, 8, 'BFBFBF'); key.number_format = '0'
    kref = f'${L(c3+7)}${r2+1}'
    for j, (name, col, fn, unit, colr) in enumerate([('🔥 Màximes', 'E', 'LARGE', 'ºC', C_T), ('🌧️ Precipitació', 'J', 'LARGE', 'mm', C_P)]):
        block(r2 + 2, c3 + j * 4, name, col, fn, unit, colr, cond_key=kref)
    widths(ws, {L(i): w for i, w in zip(range(1, 17), [4, 10, 12, 2] * 4)})
    ws.sheet_properties.tabColor = 'B7950B'

# ─── Gràfics ─────────────────────────────────────────────────────────────────
def build_graphs(wb, mlast, a, b):
    ws = wb.create_sheet('Gràfics')
    title(ws, 'GRÀFICS · Evolució mensual i diària', 'Escales i sèries enllaçades al Resum mensual i a la Sèrie diària: s\'actualitzen soles.', 20)
    nav(ws, 1, 20)
    rm = wb['Resum mensual']; sd = wb['Sèrie diària']
    cats = Reference(rm, min_col=1, min_row=5, max_row=mlast)

    ch = chart_base(LineChart(), 'Temperatura mensual (ºC)', 'ºC')
    for col, colr, dash in [(8, C_T, 'dash'), (6, 'E59866', None), (5, '7F7F7F', None), (7, '7FB3D5', None), (9, '2E75B6', 'dash')]:
        ch.add_data(Reference(rm, min_col=col, min_row=4, max_row=mlast), titles_from_data=True)
        color_series(ch.series[-1], colr, dash=dash)
    ch.set_categories(cats); ws.add_chart(ch, 'A4')

    ch = chart_base(BarChart(), 'Precipitació mensual (mm)', 'mm')
    ch.add_data(Reference(rm, min_col=10, min_row=4, max_row=mlast), titles_from_data=True)
    color_series(ch.series[0], C_P, line=False); ch.set_categories(cats); ch.legend = None
    ch.gapWidth = 60; ws.add_chart(ch, 'K4')

    ch = chart_base(BarChart(), 'Vent: ratxa màxima mensual (km/h)', 'km/h')
    ch.add_data(Reference(rm, min_col=13, min_row=4, max_row=mlast), titles_from_data=True)
    color_series(ch.series[0], C_V, line=False); ch.set_categories(cats); ch.legend = None
    ch.gapWidth = 60; ws.add_chart(ch, 'A20')

    ch = chart_base(LineChart(), 'Pressió atmosfèrica: extrems mensuals (hPa)', 'hPa')
    for col, colr in [(16, C_B), (17, 'AAB7B8')]:
        ch.add_data(Reference(rm, min_col=col, min_row=4, max_row=mlast), titles_from_data=True)
        color_series(ch.series[-1], colr)
    ch.y_axis.scaling.min = 980; ch.y_axis.scaling.max = 1040
    ch.set_categories(cats); ws.add_chart(ch, 'K20')

    ch = chart_base(BarChart(), 'Dies de calor (≥30 ºC), nits tropicals i dies de pluja', 'dies')
    for col, colr in [(18, C_T), (19, 'AF601A'), (11, C_P)]:
        ch.add_data(Reference(rm, min_col=col, min_row=4, max_row=mlast), titles_from_data=True)
        color_series(ch.series[-1], colr, line=False)
    ch.set_categories(cats); ch.gapWidth = 50; ws.add_chart(ch, 'A36')

    # Darrers 365 dies
    a365 = max(a, b - 364)
    ch = chart_base(LineChart(), 'Temperatures diàries · darrers 365 dies (ºC)', 'ºC', w=35, h=8.5)
    for col, colr in [(5, C_T), (6, C_P)]:
        ch.add_data(Reference(sd, min_col=col, min_row=a365, max_row=b), titles_from_data=False)
        color_series(ch.series[-1], colr, width=12700)
    from openpyxl.chart.series import SeriesLabel
    ch.series[0].tx = SeriesLabel(v='Tmàx'); ch.series[1].tx = SeriesLabel(v='Tmín')
    ch.set_categories(Reference(sd, min_col=1, min_row=a365, max_row=b))
    ch.x_axis.number_format = 'mmm yy'; ch.x_axis.tickLblSkip = 30; ch.x_axis.tickMarkSkip = 30
    ch.display_blanks = 'gap'
    ws.add_chart(ch, 'K36')

    ch = chart_base(BarChart(), 'Precipitació diària · darrers 365 dies (mm)', 'mm', w=35, h=7)
    ch.add_data(Reference(sd, min_col=10, min_row=a365, max_row=b), titles_from_data=False)
    color_series(ch.series[0], C_P, line=False); ch.legend = None; ch.gapWidth = 20
    ch.set_categories(Reference(sd, min_col=1, min_row=a365, max_row=b))
    ch.x_axis.number_format = 'mmm yy'; ch.x_axis.tickLblSkip = 30; ch.x_axis.tickMarkSkip = 30
    ws.add_chart(ch, 'K53')
    ws.sheet_properties.tabColor = '8E44AD'

# ─── Fulls mensuals ──────────────────────────────────────────────────────────
MCOLS = [('B', 'Tmàx', 'tmax', '0.0'), ('C', 'Tmín', 'tmin', '0.0'), ('D', 'Tmitjana', 'tmed', '0.0'),
         ('E', 'HR màx', 'hrmax', '0'), ('F', 'HR mín', 'hrmin', '0'), ('G', 'Total', 'prec', '0.0'),
         ('H', 'Int. màx', 'int_max', '0.0'), ('I', 'Ratxa màx', 'ratxa', '0.0'), ('J', 'Vel. mitjana', 'vel_mitjana', '0.0'),
         ('K', 'Dir ratxa', 'dir_ratxa', '0'), ('L', 'Dir dominant', 'dir_dominant', '@'), ('M', 'hPa màx', 'pmax', '0.0'),
         ('N', 'hPa mín', 'pmin', '0.0'), ('O', 'THW màx', 'thw_max', '0.0'), ('P', 'THW mín', 'thw_min', '0.0')]
GROUPS = [('B', 'D', 'TEMPERATURA (ºC)', C_T, F_T), ('E', 'F', 'HUMITAT (%)', C_H, F_H), ('G', 'H', 'PRECIPITACIÓ (mm · mm/h)', C_P, F_P),
          ('I', 'L', 'VENT (km/h · º)', C_V, F_V), ('M', 'N', 'PRESSIÓ (hPa)', C_B, F_B), ('O', 'P', 'SENSACIÓ THW (ºC)', C_S, F_S)]

def build_month(wb, y, m, days):
    name = f'{ABR[m-1]}{str(y)[2:]}'
    ws = wb.create_sheet(name)
    ws.cell(1, 1, f'{MESOS[m-1].upper()} {y} · Riudoms').font = f(True, 14, NAVY)
    nav(ws, 1, 16)
    for c1, c2, lab, col, bg in GROUPS:
        ws[f'{c1}2'] = lab
        ws.merge_cells(f'{c1}2:{c2}2')
        ws[f'{c1}2'].font = f(True, 9, WHITE); ws[f'{c1}2'].fill = fill(col); ws[f'{c1}2'].alignment = CENTER
    header(ws, 3, 1, ['Dia'] + [c[1] for c in MCOLS], height=28)
    first = 4
    for i, (d, r) in enumerate(days):
        row = first + i
        c = ws.cell(row, 1, d); c.number_format = 'dd/mm'; c.font = f(True, 9); c.alignment = CENTER; c.border = BOX
        if d.weekday() >= 5: c.fill = fill('F2F2F2')
        for letter, _, key, fmt in MCOLS:
            cc = ws[f'{letter}{row}']; cc.value = r.get(key)
            cc.number_format = fmt; cc.font = f(False, 9); cc.alignment = CENTER; cc.border = BOX
    last = first + len(days) - 1
    # Fila resum
    rs = last + 2
    stats = [('Mitjana', 'AVERAGE'), ('Màxim', 'MAX'), ('Mínim', 'MIN'), ('Total', 'SUM')]
    for k, (lab, fn) in enumerate(stats):
        r = rs + k
        c = ws.cell(r, 1, lab); c.font = f(True, 9, WHITE); c.fill = fill(NAVY); c.alignment = CENTER
        for letter, _, key, fmt in MCOLS:
            if key in ('dir_ratxa', 'dir_dominant'): continue
            if fn == 'SUM' and key != 'prec': continue
            cc = ws[f'{letter}{r}']
            cc.value = f'=IF(COUNT({letter}{first}:{letter}{last})=0,"—",{fn}({letter}{first}:{letter}{last}))'
            cc.number_format = fmt; cc.font = f(True, 9); cc.alignment = CENTER; cc.border = BOX; cc.fill = fill('EAF0F8')
    for col_from, col_to, _, _, bg in GROUPS:
        for col in range(ord(col_from), ord(col_to) + 1):
            for r in range(first, last + 1):
                ws[f'{chr(col)}{r}'].fill = fill(bg)
    ws.conditional_formatting.add(f'B{first}:B{last}', ColorScaleRule(start_type='num', start_value=5, start_color='5B9BD5', mid_type='num', mid_value=22, mid_color='FFFFFF', end_type='num', end_value=38, end_color='E74C3C'))
    ws.conditional_formatting.add(f'G{first}:G{last}', DataBarRule(start_type='num', start_value=0, end_type='max', color='5B9BD5', showValue=True))
    widths(ws, {'A': 7})
    for i in range(2, 17): ws.column_dimensions[L(i)].width = 9
    ws.freeze_panes = 'B4'
    # Gràfics
    cats = Reference(ws, min_col=1, min_row=first, max_row=last)
    ch = chart_base(LineChart(), 'Temperatura (ºC)', None, 16, 7)
    for col, colr in [(2, C_T), (4, '7F7F7F'), (3, C_P)]:
        ch.add_data(Reference(ws, min_col=col, min_row=3, max_row=last), titles_from_data=True); color_series(ch.series[-1], colr)
    ch.set_categories(cats); ch.x_axis.number_format = 'd'; ch.display_blanks = 'gap'; ws.add_chart(ch, 'R2')
    ch = chart_base(BarChart(), 'Precipitació (mm)', None, 16, 7)
    ch.add_data(Reference(ws, min_col=7, min_row=3, max_row=last), titles_from_data=True); color_series(ch.series[0], C_P, line=False)
    ch.set_categories(cats); ch.legend = None; ch.x_axis.number_format = 'd'; ws.add_chart(ch, 'R17')
    ch = chart_base(BarChart(), 'Vent: ratxa màxima i velocitat mitjana (km/h)', None, 16, 7)
    for col, colr in [(9, C_V), (10, 'D4AC0D')]:
        ch.add_data(Reference(ws, min_col=col, min_row=3, max_row=last), titles_from_data=True); color_series(ch.series[-1], colr, line=False)
    ch.set_categories(cats); ch.x_axis.number_format = 'd'; ws.add_chart(ch, 'R32')
    ch = chart_base(LineChart(), 'Pressió (hPa)', None, 16, 7)
    for col, colr in [(13, C_B), (14, 'AAB7B8')]:
        ch.add_data(Reference(ws, min_col=col, min_row=3, max_row=last), titles_from_data=True); color_series(ch.series[-1], colr)
    vals = [r.get(k) for _, r in days for k in ('pmax', 'pmin') if isinstance(r.get(k), (int, float))]
    if vals:
        ch.y_axis.scaling.min = (int(min(vals)) // 5) * 5 - 5; ch.y_axis.scaling.max = (int(max(vals)) // 5) * 5 + 10
    ch.set_categories(cats); ch.x_axis.number_format = 'd'; ch.display_blanks = 'gap'; ws.add_chart(ch, 'R47')
    ws.sheet_properties.tabColor = 'A6A6A6'
    ws.print_options.horizontalCentered = True
    ws.page_setup.orientation = 'landscape'; ws.page_setup.fitToWidth = 1; ws.sheet_properties.pageSetUpPr.fitToPage = True
    return name

# ─── Diccionari ──────────────────────────────────────────────────────────────
def build_dict(wb):
    ws = wb.create_sheet('Diccionari')
    title(ws, 'DICCIONARI DE DADES I QUALITAT', 'Què significa cada variable, d\'on surt i quines limitacions té la sèrie.', 5)
    nav(ws, 1, 6)
    header(ws, 4, 1, ['Variable', 'Unitat', 'Descripció', 'Instrument / càlcul', 'Columna a Sèrie diària'], height=24)
    rows = [
        ('Data', '—', 'Dia natural (hora local, Europe/Madrid)', 'Calendari', 'A'),
        ('Tmàx / Tmín', 'ºC', 'Temperatura màxima i mínima del dia', 'Sensor de temperatura de l\'ISS', 'E / F'),
        ('Tmitjana', 'ºC', 'Mitjana de totes les lectures del dia', 'Mitjana de les lectures', 'G'),
        ('HR màx / HR mín', '%', 'Humitat relativa màxima i mínima del dia', 'Higròmetre', 'H / I'),
        ('Precipitació', 'mm', 'Pluja total acumulada al dia (1 mm = 1 l/m²)', 'Pluviòmetre de bascula (0,2 mm)', 'J'),
        ('Intensitat màx', 'mm/h', 'Intensitat de pluja més alta del dia', 'Pluviòmetre', 'K'),
        ('Ratxa màx', 'km/h', 'Ratxa de vent més forta del dia', 'Anemòmetre', 'L'),
        ('Vel. mitjana', 'km/h', 'Velocitat mitjana del vent (vegeu qualitat)', 'Anemòmetre', 'M'),
        ('Dir. ratxa', 'º o punt', 'Direcció en el moment de la ratxa màxima (0º = N, 90º = E)', 'Penell', 'N'),
        ('Dir. dominant', 'punt cardinal', 'Direcció de vent més freqüent del dia (16 rumbs: N, NNE … NNO)', 'Penell', 'O'),
        ('hPa màx / mín', 'hPa', 'Pressió atmosfèrica reduïda al nivell del mar, màxima i mínima', 'Baròmetre de la consola', 'P / Q'),
        ('THW màx / mín', 'ºC', 'Índex de sensació tèrmica (temperatura + humitat + vent)', 'Calculat per Davis', 'R / S'),
        ('Amplitud', 'ºC', 'Tmàx − Tmín', 'Fórmula', 'T'),
        ('Dies seguits sense pluja', 'dies', 'Comptador de dies consecutius amb 0 mm (es reinicia si plou o falta la dada)', 'Fórmula', 'U'),
        ('Dies seguits ≥30 ºC', 'dies', 'Comptador de dies consecutius amb Tmàx ≥ 30 ºC', 'Fórmula', 'W'),
        ('Font', '—', 'Origen de la dada: Excel original o API WeatherLink v2', 'Generador', 'Y'),
    ]
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            style_cell(ws.cell(5 + i, 1 + j, v), None, bold=(j == 0), align=LEFT if j in (0, 2, 3) else CENTER)
    r = 6 + len(rows)
    ws.cell(r, 1, 'Qualitat de les dades').font = f(True, 12, NAVY)
    header(ws, r + 1, 1, ['Període', 'Variable', 'Incidència', 'Efecte', ''], height=22)
    q = [
        ('01–04/07/2025', 'Totes', 'Estació encara no instal·lada / sense registre', 'Dies en blanc'),
        ('12/2025 – 17/07/2026', 'Int. màx, THW', 'No disponibles a les dades d\'aquest període (tornen a haver-n\'hi des del 18/07/2026)', 'Columnes en blanc; rècords calculats amb els mesos que en tenen'),
        ('Des de 12/2025', 'Vel. mitjana', 'Canvi de criteri: fins a 11/2025 ≈ màxim de la mitjana 10-minutal; des de 12/2025 mitjana diària real', 'Els valors anteriors són més alts; no comparar directament'),
        ('04/2026 i 06/2026', 'HR màx / mín', 'Sense dades d\'humitat', 'HR en blanc'),
        ('04/2026 i 06/2026', 'hPa màx / mín', 'Només una lectura diària (màx = mín)', 'L\'oscil·lació diària de pressió no és representativa'),
        ('18/07/2026 →', 'Totes', 'Dades descarregades automàticament de WeatherLink cada nit', 'Columna Font = "WeatherLink API"'),
    ]
    for i, row in enumerate(q):
        for j, v in enumerate(row):
            style_cell(ws.cell(r + 2 + i, 1 + j, v), None, align=LEFT)
    widths(ws, {'A': 24, 'B': 16, 'C': 58, 'D': 48, 'E': 18})
    ws.sheet_properties.tabColor = '7F7F7F'

# ─── Portada ─────────────────────────────────────────────────────────────────
def build_cover(wb, a, b, sheet_list, updated):
    ws = wb['Portada']
    ws.sheet_view.showGridLines = False
    widths(ws, {'A': 3, 'B': 26, 'C': 14, 'D': 14, 'E': 3, 'F': 26, 'G': 14, 'H': 14, 'I': 3})
    ws.merge_cells('B2:H2')
    ws['B2'] = 'ESTACIÓ METEOROLÒGICA DE RIUDOMS'; ws['B2'].font = f(True, 22, WHITE); ws['B2'].fill = fill(NAVY)
    ws['B2'].alignment = Alignment(horizontal='left', vertical='center', indent=1); ws.row_dimensions[2].height = 44
    ws.merge_cells('B3:H3')
    ws['B3'] = 'Sèrie meteorològica diària · Baix Camp (Tarragona) · Davis Vantage Vue'
    ws['B3'].font = f(False, 11, WHITE); ws['B3'].fill = fill('2E4A7D'); ws['B3'].alignment = Alignment(indent=1, vertical='center')
    ws.row_dimensions[3].height = 22
    A = rng('A', a, b)
    info = [('Ubicació', 'Riudoms (Baix Camp) · 41,1548º N, 1,0455º E · ≈130 m'),
            ('Període', f'=TEXT(MIN({A}),"dd/mm/yyyy")&"  →  "&TEXT(MAX({A}),"dd/mm/yyyy")'),
            ('Dies amb dades', f'=COUNT({rng("E",a,b)})&" de "&ROWS({A})&" dies"'),
            ('Darrera actualització', updated)]
    for i, (k, v) in enumerate(info):
        ws.cell(5 + i, 2, k).font = f(True, 10, MUTED)
        c = ws.cell(5 + i, 3, v); c.font = f(False, 10); ws.merge_cells(start_row=5 + i, start_column=3, end_row=5 + i, end_column=8)
    ws['C8'].comment = Comment('Data i hora en què el generador automàtic va construir aquest fitxer (hora de Madrid).', 'Claude')

    # Bloc: darrer dia
    LR = f'MATCH(MAX({A}),{A},0)'
    def last(col): return f'=IFERROR(IF(INDEX({rng(col,a,b)},{LR})="","—",INDEX({rng(col,a,b)},{LR})),"—")'
    ws.merge_cells('B10:D10'); ws['B10'] = 'EL DARRER DIA'; ws['B10'].font = f(True, 11, WHITE); ws['B10'].fill = fill(C_T)
    ws['B11'] = f'=TEXT(MAX({A}),"dd/mm/yyyy")'; ws['B11'].font = f(True, 12, NAVY)
    kp = [('Temperatura màxima', 'E', 'ºC'), ('Temperatura mínima', 'F', 'ºC'), ('Precipitació', 'J', 'mm'),
          ('Ratxa màxima', 'L', 'km/h'), ('Pressió màxima', 'P', 'hPa'), ('Humitat mínima', 'I', '%')]
    for i, (lab, col, u) in enumerate(kp):
        r = 12 + i
        ws.cell(r, 2, lab).font = f(False, 10)
        c = ws.cell(r, 3, last(col)); c.font = f(True, 12, INK); c.number_format = '0.0' if u != '%' else '0'; c.alignment = Alignment(horizontal='right')
        ws.cell(r, 4, u).font = f(False, 9, MUTED)
        for cc in range(2, 5): ws.cell(r, cc).border = Border(bottom=thin)
    # Bloc: mes i any en curs
    ws.merge_cells('F10:H10'); ws['F10'] = 'MES I ANY EN CURS'; ws['F10'].font = f(True, 11, WHITE); ws['F10'].fill = fill(C_P)
    KEY = f'(YEAR(MAX({A}))*100+MONTH(MAX({A})))'
    YR = f'YEAR(MAX({A}))'
    ws['F11'] = f'=INDEX({{"Gener","Febrer","Març","Abril","Maig","Juny","Juliol","Agost","Setembre","Octubre","Novembre","Desembre"}},MONTH(MAX({A})))&" "&{YR}'
    ws['F11'].font = f(True, 12, NAVY)
    mk = [('Tmitjana del mes', f'=IFERROR(AVERAGEIFS({rng("G",a,b)},{rng("D",a,b)},{KEY}),"—")', 'ºC', '0.0'),
          ('Precipitació del mes', f'=SUMIFS({rng("J",a,b)},{rng("D",a,b)},{KEY})', 'mm', '0.0'),
          ('Precipitació de l\'any', f'=SUMIFS({rng("J",a,b)},{rng("B",a,b)},{YR})', 'mm', '0.0'),
          ('Dies de pluja de l\'any', f'=COUNTIFS({rng("B",a,b)},{YR},{rng("J",a,b)},">0")', 'dies', '0'),
          ('Dies sense ploure (ara)', f'=IFERROR(INDEX({rng("U",a,b)},{LR})+0,"—")', 'dies', '0'),
          ('Tmàx de l\'any', f'=_xlfn.MAXIFS({rng("E",a,b)},{rng("B",a,b)},{YR})', 'ºC', '0.0')]
    for i, (lab, fo, u, fm) in enumerate(mk):
        r = 12 + i
        ws.cell(r, 6, lab).font = f(False, 10)
        c = ws.cell(r, 7, fo); c.font = f(True, 12); c.number_format = fm; c.alignment = Alignment(horizontal='right')
        ws.cell(r, 8, u).font = f(False, 9, MUTED)
        for cc in range(6, 9): ws.cell(r, cc).border = Border(bottom=thin)
    # Rècords absoluts ràpids
    ws.merge_cells('B19:H19'); ws['B19'] = 'RÈCORDS ABSOLUTS DE L\'ESTACIÓ'; ws['B19'].font = f(True, 11, WHITE); ws['B19'].fill = fill('B7950B')
    RC = "'Rècords i extrems'"
    rec = [(5, 'Màxima més alta'), (6, 'Mínima més baixa'), (11, 'Pluja en un dia'), (13, 'Ratxa més forta')]
    for i, (rr, lab) in enumerate(rec):
        col0 = 2 if i % 2 == 0 else 6
        r = 20 + (i // 2) * 2
        ws.cell(r, col0, lab).font = f(False, 9, MUTED)
        c = ws.cell(r + 1, col0, f'={RC}!C{rr}'); c.font = f(True, 16, NAVY); c.number_format = '0.0'; c.alignment = Alignment(horizontal='left')
        c = ws.cell(r + 1, col0 + 1, f'={RC}!D{rr}'); c.font = f(False, 10, MUTED)
        c = ws.cell(r + 1, col0 + 2, f'={RC}!E{rr}'); c.font = f(False, 10, MUTED); c.number_format = 'dd/mm/yyyy'
    # Índex
    ws.merge_cells('B25:H25'); ws['B25'] = 'CONTINGUT DEL LLIBRE'; ws['B25'].font = f(True, 11, WHITE); ws['B25'].fill = fill(NAVY)
    for i, (sh, desc) in enumerate(sheet_list):
        r = 26 + i
        c = ws.cell(r, 2, sh); c.hyperlink = f"#'{sh}'!A1"; c.font = Font(name=FONT, size=10, color=C_P, underline='single', bold=True)
        ws.cell(r, 3, desc).font = f(False, 9, MUTED)
        ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=8)
    r = 27 + len(sheet_list)
    for t in ['Actualització automàtica: cada nit a la 01:00 s\'afegeix el dia anterior (WeatherLink v2 → GitHub → aquest llibre).',
              'No editis aquest fitxer a mà: es regenera cada nit. Per corregir una dada, edita data/estacio/ al repositori Meteo-Riudoms.']:
        ws.cell(r, 2, '• ' + t).font = f(False, 9, MUTED, True); r += 1
    ws.sheet_properties.tabColor = NAVY

# ─── Main ────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(__file__), '..', '..'))
    ap.add_argument('--updated', default=None)
    o = ap.parse_args()
    data = load(o.repo)
    wb = Workbook()
    wb.active.title = 'Portada'
    a, b = 5, 4 + len(data)
    # mesos amb alguna dada
    months = sorted({(d.year, d.month) for d, r in data if r['font']})
    years = sorted({y for y, _ in months})
    mlast = build_mensual(wb, months, a, b)
    build_anual(wb, years, a, b)
    build_records(wb, a, b)
    build_top(wb, a, b, months, mlast)
    build_serie(wb, data)
    build_graphs(wb, mlast, a, b)
    build_dict(wb)
    mnames = []
    for y, m in months:
        days = [(d, r) for d, r in data if d.year == y and d.month == m]
        mnames.append(build_month(wb, y, m, days))
    order = ['Portada', 'Rècords i extrems', 'Resum mensual', 'Resum anual', 'TOP 10', 'Gràfics', 'Sèrie diària', 'Diccionari'] + mnames
    wb._sheets = [wb[n] for n in order]
    updated = o.updated or dt.datetime.now().strftime('%d/%m/%Y %H:%M')
    desc = {'Rècords i extrems': 'Valors més extrems de tota la sèrie, ratxes i avís de nou rècord',
            'Resum mensual': 'Estadístiques de cada mes i comparació amb l\'any anterior',
            'Resum anual': 'Estadístiques de cada any natural i del període complet',
            'TOP 10': 'Els 10 dies més extrems, rànquing de mesos i explorador mensual',
            'Gràfics': 'Evolució mensual i darrers 365 dies',
            'Sèrie diària': 'Base de dades: un dia per fila',
            'Diccionari': 'Definició de variables i incidències de qualitat'}
    build_cover(wb, a, b, [(n, desc[n]) for n in order[1:8]] + [(f'{mnames[0]} … {mnames[-1]}', 'Un full per mes amb dades diàries i 4 gràfics')], updated)
    # l'enllaç del rang de mesos apunta al darrer mes
    ws = wb['Portada']; ws.cell(26 + 7, 2).hyperlink = f"#'{mnames[-1]}'!A1"
    for w in wb.worksheets:
        w.page_setup.orientation = 'landscape'
        w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True
    wb.save(o.out)
    print(f'OK {o.out}: {len(data)} dies, {len(months)} mesos, darrer dia {data[-1][0]}')

if __name__ == '__main__':
    main()
