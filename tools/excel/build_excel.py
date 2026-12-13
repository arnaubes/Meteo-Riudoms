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
import argparse, csv, json, glob, os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
# Claus auxiliars: estació (any·10 + 1 hivern DGF, 2 primavera, 3 estiu, 4 tardor) i any hidrològic (set–ago)
AUX = [('AK', '_estació', '=IF(OR(C{r}=12,C{r}<=2),(B{r}+(C{r}=12))*10+1,B{r}*10+INT((C{r}-3)/3)+2)'),
       ('AL', '_any_hidro', '=IF(C{r}>=9,B{r},B{r}-1)')]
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
        for col, _n, fo in AUX:
            ws[f'{col}{row}'] = fo.format(r=row)
        for col, tb in TB.items():
            cond = f'AND(ISNUMBER({col}{row}),{col}{row}>0)' if col in 'JK' else f'ISNUMBER({col}{row})'
            ws[f'{tb}{row}'] = f'=IF({cond},{col}{row}+ROW()*0.0000001,"")'
    ws.freeze_panes = 'B5'
    ws.auto_filter.ref = f'A4:Y{last}'
    widths(ws, {'A': 11.5, 'B': 6, 'C': 5, 'D': 8, 'Y': 22})
    for c in 'EFGHIJKLMNOPQRSTUW': ws.column_dimensions[c].width = 9.5
    for c in ['V', 'X', 'AK', 'AL'] + list(TB.values()):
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
def build_top(wb, a, b, months, rm):
    f0, mlast = rm['first'], rm['last']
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
            ('🌡️ Mesos més càlids (Tmitjana)', rm['tb_t'], None, 'ºC', C_T), ('🌧️ Mesos més plujosos', rm['tb_p'], None, 'mm', C_P)]):
        c = 1 + j * 4
        ws.cell(r2 + 2, c, name).font = f(True, 11, colr)
        header(ws, r2 + 3, c, ['#', f'Valor ({unit})', 'Mes'], color=colr, height=20)
        T = f'{RM}!${tbcol}${f0}:${tbcol}${mlast}'
        for k in range(1, min(10, len(months)) + 1):
            rr = r2 + 3 + k
            for jj, v in enumerate([k, f'=IFERROR(ROUND(LARGE({T},{k}),1),"—")',
                                    f'=IFERROR(INDEX({RM}!$A${f0}:$A${mlast},MATCH(LARGE({T},{k}),{T},0)),"—")']):
                style_cell(ws.cell(rr, c + jj, v), ['0', '0.0', '@'][jj], bold=(jj == 1 and k <= 3))
    # ③ Explorador mensual
    c3 = 9
    ws.cell(r2, c3, '③ EXPLORADOR MENSUAL').font = f(True, 12, NAVY)
    ws.cell(r2 + 1, c3, 'Tria un mes a la cel·la groga →').font = f(False, 9, MUTED, True)
    sel = ws.cell(r2 + 1, c3 + 3, f'{MESOS[months[-1][1]-1]} {months[-1][0]}')
    style_cell(sel, None, bold=True, bg='FFF2CC'); ws.merge_cells(start_row=r2 + 1, start_column=c3 + 3, end_row=r2 + 1, end_column=c3 + 5)
    dv = DataValidation(type='list', formula1=f"={RM}!$A${f0}:$A${mlast}", allow_blank=False)
    ws.add_data_validation(dv); dv.add(sel)
    key = ws.cell(r2 + 1, c3 + 7, f'=INDEX({RM}!${rm['key']}${f0}:${rm['key']}${mlast},MATCH({L(c3+3)}{r2+1},{RM}!$A${f0}:$A${mlast},0))')
    key.font = f(False, 8, 'BFBFBF'); key.number_format = '0'
    kref = f'${L(c3+7)}${r2+1}'
    for j, (name, col, fn, unit, colr) in enumerate([('🔥 Màximes', 'E', 'LARGE', 'ºC', C_T), ('🌧️ Precipitació', 'J', 'LARGE', 'mm', C_P)]):
        block(r2 + 2, c3 + j * 4, name, col, fn, unit, colr, cond_key=kref)
    widths(ws, {L(i): w for i, w in zip(range(1, 17), [4, 10, 12, 2] * 4)})
    ws.sheet_properties.tabColor = 'B7950B'

# ─── Fulls mensuals ──────────────────────────────────────────────────────────
MCOLS = [('B', 'Tmàx', 'tmax', '0.0'), ('C', 'Tmín', 'tmin', '0.0'), ('D', 'Tmitjana', 'tmed', '0.0'),
         ('E', 'HR màx', 'hrmax', '0'), ('F', 'HR mín', 'hrmin', '0'), ('G', 'Total', 'prec', '0.0'),
         ('H', 'Int. màx', 'int_max', '0.0'), ('I', 'Ratxa màx', 'ratxa', '0.0'), ('J', 'Vel. mitjana', 'vel_mitjana', '0.0'),
         ('K', 'Dir ratxa', 'dir_ratxa', '0'), ('L', 'Dir dominant', 'dir_dominant', '@'), ('M', 'hPa màx', 'pmax', '0.0'),
         ('N', 'hPa mín', 'pmin', '0.0'), ('O', 'THW màx', 'thw_max', '0.0'), ('P', 'THW mín', 'thw_min', '0.0')]
GROUPS = [('B', 'D', 'TEMPERATURA (ºC)', C_T, F_T), ('E', 'F', 'HUMITAT (%)', C_H, F_H), ('G', 'H', 'PRECIPITACIÓ (mm · mm/h)', C_P, F_P),
          ('I', 'L', 'VENT (km/h · º)', C_V, F_V), ('M', 'N', 'PRESSIÓ (hPa)', C_B, F_B), ('O', 'P', 'SENSACIÓ THW (ºC)', C_S, F_S)]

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

# ─── Taules estadístiques (v2) ───────────────────────────────────────────────
import tempfile
import pandas as pd
from openpyxl.drawing.image import Image as XLImage
from openpyxl.formatting.rule import Rule
import stats as ST
import charts as CH

ALL = [s[0] for s in ST.SPEC]
NO_MONTHLY = {'cov', 'd_t', 'd_p'}

def days_in_month(y, m):
    return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days

def add_image(ws, path, anchor, width_px):
    img = XLImage(path)
    ratio = img.height / img.width
    img.width = width_px; img.height = int(width_px * ratio)
    ws.add_image(img, anchor)
    return img.height

def notes(ws, row, col, items, title_txt='Notes'):
    ws.cell(row, col, title_txt).font = f(True, 10, NAVY)
    for k, t in enumerate(items):
        ws.cell(row + 1 + k, col, '• ' + t).font = f(False, 9, MUTED)
    return row + 1 + len(items)

def build_mensual(wb, ctx, months):
    ws = wb.create_sheet('Resum mensual')
    title(ws, 'RESUM MENSUAL · totes les estadístiques', 'Cada fila és un mes. En vermell, el valor més alt de cada columna; en blau, el més baix. Una línia separa els anys.', 30)
    nav(ws, 1, 12)
    rows = [{'label': f'{MESOS[m-1]} {y}', 'cond_col': 'D', 'cond_val': y * 100 + m, 'days': days_in_month(y, m), 'key': y * 100 + m}
            for y, m in months]
    cols, last = ST.table(ws, ctx, 4, 1, rows, ALL, label_head='Mes', key_header='Clau', delta_key_col=True)
    first = 6
    # separadors d'any
    for i, (y, m) in enumerate(months):
        if m == 1 and i > 0:
            for c in range(1, ws.max_column + 1):
                cell = ws.cell(first + i, c)
                cell.border = Border(top=Side(style='medium', color=NAVY), left=thin, right=thin, bottom=thin)
    # columnes auxiliars de desempat per al rànquing de mesos (TOP 10)
    lc = ws.max_column + 1
    tb_t, tb_p = L(lc), L(lc + 1)
    for r in range(first, last + 1):
        ws[f'{tb_t}{r}'] = f'=IF(ISNUMBER({cols["tmed"]}{r}),{cols["tmed"]}{r}+ROW()*0.0000001,"")'
        ws[f'{tb_p}{r}'] = f'=IF(ISNUMBER({cols["pr"]}{r}),{cols["pr"]}{r}+ROW()*0.0000001,"")'
    ws.column_dimensions[tb_t].hidden = True; ws.column_dimensions[tb_p].hidden = True
    ws.conditional_formatting.add(f'{cols["cov"]}{first}:{cols["cov"]}{last}', CellIsRule(operator='lessThan', formula=['0.9'], font=Font(name=FONT, color='C0392B', italic=True)))
    ws.freeze_panes = ws[f'C{first}']
    notes(ws, last + 2, 1, [
        'Mitjana, mediana, desviació estàndard i percentils es calculen amb els valors diaris del mes. P90 Tmàx = valor que només superen el 10 % dels dies; P10 Tmín = valor per sota del qual hi ha el 10 % de les nits.',
        'Graus-dia: calefacció = Σ (18 − Tmitjana) dels dies amb Tmitjana < 18 ºC; refrigeració = Σ (Tmitjana − 21) dels dies amb Tmitjana > 21 ºC.',
        'Cobertura = dies amb dades / dies del mes (en vermell si és inferior al 90 %; aleshores els totals i recomptes del mes poden quedar curts).',
        'Direcció dominant = direcció de vent dominant més repetida entre els dies del mes. Δ = diferència amb el mateix mes de l\'any anterior.'])
    ws.sheet_properties.tabColor = C_P
    return {'first': first, 'last': last, 'key': cols['_key'], 'tb_t': tb_t, 'tb_p': tb_p, 'cols': cols}

def build_anual(wb, ctx, years, data):
    ws = wb.create_sheet('Resum anual')
    title(ws, 'RESUM ANUAL', 'Any natural (gener–desembre). 2025 comença l\'1 de juliol i l\'any en curs arriba fins a l\'últim dia amb dades: compara\'ls amb prudència.', 30)
    nav(ws, 1, 12)
    rows = []
    for y in years:
        nd = sum(1 for d, _ in data if d.year == y)
        rows.append({'label': str(y), 'cond_col': 'B', 'cond_val': y, 'days': nd})
    rows.append({'label': 'Tot el període', 'cond_col': None, 'cond_val': None, 'days': len(data)})
    ids = [i for i in ALL if i not in ('d_t', 'd_p')]
    cols, last = ST.table(ws, ctx, 4, 1, rows, ids, label_head='Any', total_rows=(len(rows) - 1,))
    # Any hidrològic
    r = last + 3
    ws.cell(r, 1, 'ANY HIDROLÒGIC (1 de setembre – 31 d\'agost)').font = f(True, 12, NAVY)
    ws.cell(r + 1, 1, 'L\'any hidrològic és el període de referència habitual per a estudis de precipitació a Catalunya.').font = f(False, 9, MUTED, True)
    hy = sorted({(d.year if d.month >= 9 else d.year - 1) for d, rr in data if rr['font']})
    hrows = []
    for h in hy:
        nd = sum(1 for d, _ in data if (d.year if d.month >= 9 else d.year - 1) == h)
        hrows.append({'label': f'{h}-{str(h+1)[2:]}', 'cond_col': 'AL', 'cond_val': h, 'days': nd})
    hid = ['n', 'cov', 'tmed', 'tx_abs', 'tx_d', 'tn_abs', 'tn_d', 'pr', 'pr_d0', 'pr_d1', 'pr_d10', 'pr_d30', 'pr_max', 'pr_dd', 'w_gust', 'w_gd', 'i_fd', 'i_tr']
    _, last2 = ST.table(ws, ctx, r + 3, 1, hrows, hid, label_head='Any hidrològic', highlight=len(hrows) > 1)
    notes(ws, last2 + 2, 1, ['El 2025-26 comença l\'1 de setembre de 2025; el primer període (2024-25) només té juliol i agost de 2025.',
                             'Totes les cel·les són fórmules sobre la Sèrie diària: s\'actualitzen soles cada nit.'])
    ws.freeze_panes = 'B6'
    ws.sheet_properties.tabColor = C_P

def build_clima(wb, ctx, data, rm):
    ws = wb.create_sheet('Climatologia')
    nyears = len({d.year for d, r in data if r['font']})
    title(ws, 'CLIMATOLOGIA · per mes de l\'any i per estacions',
          'Agrupa tots els anys disponibles. Per a valors climàtics normals es necessiten 30 anys (OMM): aquests valors són provisionals i guanyaran pes cada any.', 30)
    nav(ws, 1, 12)
    ws.cell(4, 1, '① PER MES DE L\'ANY (tots els anys junts, a partir dels valors diaris)').font = f(True, 12, NAVY)
    rows = [{'label': MESOS[m - 1], 'cond_col': 'C', 'cond_val': m} for m in range(1, 13)]
    ids = ['n', 'tmed', 'tmed_md', 'tmed_sd', 'tx', 'tx_md', 'tx_p90', 'tx_abs', 'tx_d', 'tn', 'tn_md', 'tn_p10', 'tn_abs', 'tn_d', 'amp',
           'pr_max', 'pr_dd', 'pr_int', 'w_avg', 'w_gust', 'w_gd', 'w_dir', 'hr', 'hr_min', 'p_avg', 'p_max', 'p_min']
    cols, last = ST.table(ws, ctx, 5, 1, rows, ids, label_head='Mes')
    # Precipitació mensual a partir del Resum mensual (només mesos amb cobertura ≥ 90 %)
    c0 = ws.max_column + 2
    RMn = "'Resum mensual'"
    rk = f"{RMn}!${rm['key']}${rm['first']}:${rm['key']}${rm['last']}"
    rp = f"{RMn}!${rm['cols']['pr']}${rm['first']}:${rm['cols']['pr']}${rm['last']}"
    rcv = f"{RMn}!${rm['cols']['cov']}${rm['first']}:${rm['cols']['cov']}${rm['last']}"
    rt = f"{RMn}!${rm['cols']['tmed']}${rm['first']}:${rm['cols']['tmed']}${rm['last']}"
    ws.cell(5, c0, 'PRECIPITACIÓ MENSUAL (mesos complets ≥90 %)')
    ws.merge_cells(start_row=5, start_column=c0, end_row=5, end_column=c0 + 5)
    ws.cell(5, c0).font = Font(name=FONT, bold=True, size=9, color=WHITE); ws.cell(5, c0).fill = fill('2E75B6'); ws.cell(5, c0).alignment = CENTER
    header(ws, 6, c0, ['Anys\ncomplets', 'Precip.\nmitjana', 'Precip.\nmediana', 'Precip.\nmínima', 'Precip.\nmàxima', 'Tmitjana\nmensual mitjana'], height=40)
    for i, m in enumerate(range(1, 13)):
        r = 7 + i
        M = f'(MOD({rk},100)={m})*({rcv}>=0.9)*ISNUMBER({rp})'
        fo = [f'=SUMPRODUCT({M})',
              (f'=IF(SUMPRODUCT({M})=0,"—",SUMPRODUCT({M},{rp})/SUMPRODUCT({M}))', False),
              (f'=IF(SUMPRODUCT({M})=0,"—",MEDIAN(IF({M},{rp})))', True),
              (f'=IF(SUMPRODUCT({M})=0,"—",MIN(IF({M},{rp})))', True),
              (f'=IF(SUMPRODUCT({M})=0,"—",MAX(IF({M},{rp})))', True),
              (f'=IF(SUMPRODUCT({M}*ISNUMBER({rt}))=0,"—",SUMPRODUCT({M}*ISNUMBER({rt}),{rt})/SUMPRODUCT({M}*ISNUMBER({rt})))', False)]
        for j, v in enumerate(fo):
            ref = f'{L(c0 + j)}{r}'
            if isinstance(v, tuple):
                ws[ref] = ArrayFormula(ref, v[0]) if v[1] else v[0]
            else:
                ws[ref] = v
            style_cell(ws[ref], '0' if j == 0 else '0.0')
        for j in range(1, 6):
            ws.conditional_formatting.add(f'{L(c0 + j)}7:{L(c0 + j)}18', Rule(type='top10', rank=1, dxf=ST.HI_MAX))
            ws.conditional_formatting.add(f'{L(c0 + j)}7:{L(c0 + j)}18', Rule(type='top10', rank=1, bottom=True, dxf=ST.HI_MIN))
    for j in range(6): ws.column_dimensions[L(c0 + j)].width = 10.5
    # ② Estacions
    r = last + 3
    ws.cell(r, 1, '② PER ESTACIONS (hivern = desembre, gener i febrer; primavera = MAM; estiu = JJA; tardor = SON)').font = f(True, 12, NAVY)
    seas = sorted({((d.year + (d.month == 12)) * 10 + 1) if d.month in (12, 1, 2) else d.year * 10 + (d.month - 3) // 3 + 2
                   for d, rr in data if rr['font']})
    noms = {1: 'Hivern', 2: 'Primavera', 3: 'Estiu', 4: 'Tardor'}
    srows = []
    for k in seas:
        y, s_ = divmod(k, 10)
        lab = f'{noms[s_]} {y-1}-{str(y)[2:]}' if s_ == 1 else f'{noms[s_]} {y}'
        nd = sum(1 for d, _ in data if (((d.year + (d.month == 12)) * 10 + 1) if d.month in (12, 1, 2) else d.year * 10 + (d.month - 3) // 3 + 2) == k)
        srows.append({'label': lab, 'cond_col': 'AK', 'cond_val': k, 'days': nd})
    sids = [i for i in ALL if i not in ('d_t', 'd_p')]
    _, last2 = ST.table(ws, ctx, r + 1, 1, srows, sids, label_head='Estació', label_width=18)
    notes(ws, last2 + 2, 1, [
        f'Ara mateix la sèrie té {nyears} anys naturals (incomplets): un mes amb un sol any de dades no és encara una "normal" climàtica.',
        'Les medianes i percentils són més robustos que les mitjanes davant de dies extrems: són els indicadors recomanats per comparar períodes.',
        'La precipitació mensual mitjana només fa servir mesos amb almenys el 90 % de dies registrats, per no infravalorar-la.'])
    ws.freeze_panes = 'B7'
    ws.sheet_properties.tabColor = '117A65'

def build_year(wb, ctx, y, data, df, tmp):
    name = f'Any {y}'
    ws = wb.create_sheet(name)
    title(ws, f'ANY {y} · RIUDOMS', 'Resum de cada mes de l\'any i total anual. En vermell / blau, el mes amb el valor més alt / més baix de cada columna.', 30)
    nav(ws, 1, 12)
    rows = [{'label': MESOS[m - 1], 'cond_col': 'D', 'cond_val': y * 100 + m, 'days': days_in_month(y, m)} for m in range(1, 13)]
    nd = sum(1 for d, _ in data if d.year == y)
    rows.append({'label': f'TOTAL {y}', 'cond_col': 'B', 'cond_val': y, 'days': nd})
    ids = [i for i in ALL if i not in ('d_t', 'd_p')]
    cols, last = ST.table(ws, ctx, 4, 1, rows, ids, label_head='Mes', total_rows=(12,))
    ws.freeze_panes = 'B6'
    # gràfics
    dy = df[df.index.year == y]
    r = last + 3
    if dy.tmax.notna().any():
        m = monthly_frame(dy)
        p1 = CH.monthly_overview(m, f'Any {y}: temperatura i precipitació mensual', 'Valors mensuals calculats a partir de les dades diàries', os.path.join(tmp, f'y{y}_m.png'))
        h = add_image(ws, p1, f'A{r}', 1000); r += int(h / 20) + 2
        p2 = CH.daily_temperature(dy, f'Any {y}: temperatures diàries', 'Tmàx i Tmín de cada dia; línia negra = mitjana mòbil de 15 dies', os.path.join(tmp, f'y{y}_d.png'))
        add_image(ws, p2, f'A{r}', 1000)
    ws.sheet_properties.tabColor = '2E4A7D'
    return name

def monthly_frame(d):
    g = d.groupby(d.index.to_period('M'))
    m = pd.DataFrame({'tmed': g.tmed.mean(), 'tmax_mean': g.tmax.mean(), 'tmin_mean': g.tmin.mean(),
                      'tmax_abs': g.tmax.max(), 'tmin_abs': g.tmin.min(), 'prec': g.prec.sum(min_count=1),
                      'n': g.tmax.count()})
    return m[m.n > 0]

def build_month(wb, y, m, days, df, tmp):
    name = f'{ABR[m-1]}{str(y)[2:]}'
    ws = wb.create_sheet(name)
    ws.cell(1, 1, f'{MESOS[m-1].upper()} {y} · Riudoms').font = f(True, 14, NAVY)
    ws.cell(2, 1, 'En vermell, el valor més alt del mes de cada variable; en blau, el més baix.').font = f(False, 9, MUTED, True)
    nav(ws, 1, 16)
    for c1, c2, lab, col, bg in GROUPS:
        ws[f'{c1}3'] = lab
        ws.merge_cells(f'{c1}3:{c2}3')
        ws[f'{c1}3'].font = f(True, 9, WHITE); ws[f'{c1}3'].fill = fill(col); ws[f'{c1}3'].alignment = CENTER
    header(ws, 4, 1, ['Dia'] + [c[1] for c in MCOLS], height=28)
    first = 5
    for i, (d, r) in enumerate(days):
        row = first + i
        c = ws.cell(row, 1, d); c.number_format = 'dd/mm'; c.font = f(True, 9); c.alignment = CENTER; c.border = BOX
        if d.weekday() >= 5: c.fill = fill('F2F2F2')
        for letter, _, key, fmt in MCOLS:
            cc = ws[f'{letter}{row}']; cc.value = r.get(key)
            cc.number_format = fmt; cc.font = f(False, 9); cc.alignment = CENTER; cc.border = BOX
    last = first + len(days) - 1
    for col_from, col_to, _, _, bg in GROUPS:
        for col in range(ord(col_from), ord(col_to) + 1):
            for r in range(first, last + 1):
                ws[f'{chr(col)}{r}'].fill = fill(bg)
    # ressaltar extrems de cada variable
    for letter, _, key, fmt in MCOLS:
        if key in ('dir_ratxa', 'dir_dominant'): continue
        rg = f'{letter}{first}:{letter}{last}'
        if key in ('prec', 'int_max'):
            ws.conditional_formatting.add(rg, FormulaRule(formula=[f'AND({letter}{first}>0,{letter}{first}=MAX(${letter}${first}:${letter}${last}))'], font=ST.HI_MAX.font, fill=ST.HI_MAX.fill))
        else:
            ws.conditional_formatting.add(rg, Rule(type='top10', rank=1, dxf=ST.HI_MAX))
            ws.conditional_formatting.add(rg, Rule(type='top10', rank=1, bottom=True, dxf=ST.HI_MIN))
    # files de resum
    rs = last + 2
    stats = [('Mitjana', 'AVERAGE', None), ('Mediana', 'MEDIAN', None), ('Màxim', 'MAX', 'HI'), ('Dia del màxim', 'DMAX', None),
             ('Mínim', 'MIN', 'LO'), ('Dia del mínim', 'DMIN', None), ('Total', 'SUM', None)]
    for k, (lab, fn, tone) in enumerate(stats):
        r = rs + k
        c = ws.cell(r, 1, lab); c.font = f(True, 8.5, WHITE); c.fill = fill(NAVY); c.alignment = CENTER
        for letter, _, key, fmt in MCOLS:
            if key in ('dir_ratxa',): continue
            if key == 'dir_dominant': continue
            if fn == 'SUM' and key != 'prec': continue
            R = f'{letter}{first}:{letter}{last}'
            cc = ws[f'{letter}{r}']
            if fn in ('DMAX', 'DMIN'):
                ref = f'{letter}{r-1}'
                cc.value = f'=IFERROR(INDEX($A${first}:$A${last},MATCH({ref},{R},0)),"—")'
                cc.number_format = 'dd/mm'
            else:
                cc.value = f'=IF(COUNT({R})=0,"—",{fn}({R}))'
                cc.number_format = fmt
            cc.font = f(True, 9, '1B4F72' if tone == 'LO' else 'B03A2E' if tone == 'HI' else INK)
            cc.alignment = CENTER; cc.border = BOX; cc.fill = fill('FADBD8' if tone == 'HI' else 'D6EAF8' if tone == 'LO' else 'EAF0F8')
    rd = rs + len(stats) + 1
    ws.cell(rd, 1, 'Direcció de vent dominant més freqüent del mes:').font = f(True, 9, NAVY)
    cnt = f'COUNTIF(L{first}:L{last},{ST.CARDS})'
    ws[f'F{rd}'] = ArrayFormula(f'F{rd}', f'=IF(MAX({cnt})=0,"—",INDEX({ST.CARDS},MATCH(MAX({cnt}),{cnt},0)))')
    ws[f'F{rd}'].font = f(True, 10, NAVY)
    widths(ws, {'A': 9})
    for i in range(2, 17): ws.column_dimensions[L(i)].width = 9
    ws.freeze_panes = 'B5'
    # gràfic
    dm = df[(df.index.year == y) & (df.index.month == m)]
    p = CH.month_figure(dm, f'{MESOS[m-1]} {y} · Riudoms', os.path.join(tmp, f'm{y}{m:02d}.png'))
    add_image(ws, p, 'R2', 760)
    ws.sheet_properties.tabColor = 'A6A6A6'
    return name

def build_graphs(wb, df, tmp):
    ws = wb.create_sheet('Gràfics')
    title(ws, 'GRÀFICS · Evolució i comparació', 'Imatges regenerades cada nit amb totes les dades. Una sola escala per panell; etiquetes als valors extrems.', 16)
    nav(ws, 1, 16)
    r = 4
    figs = [
        CH.monthly_overview(monthly_frame(df), 'Evolució mensual de tota la sèrie', 'Temperatura i precipitació de cada mes · les línies verticals separen els anys', os.path.join(tmp, 'g_m.png')),
        CH.daily_temperature(df, 'Temperatures diàries de tota la sèrie', 'Tmàx i Tmín de cada dia; línia negra = mitjana mòbil de 15 dies', os.path.join(tmp, 'g_d.png')),
        CH.year_compare(df, os.path.join(tmp, 'g_y.png')),
        CH.cumulative_precip(df, os.path.join(tmp, 'g_c.png')),
        CH.monthly_boxplots(df, os.path.join(tmp, 'g_b.png')),
        CH.calendar_heatmap(df, os.path.join(tmp, 'g_h.png')),
        CH.wind_figure(df, os.path.join(tmp, 'g_w.png')),
        CH.pressure_daily(df, os.path.join(tmp, 'g_p.png')),
    ]
    for p in figs:
        h = add_image(ws, p, f'A{r}', 1000)
        r += int(h / 20) + 2
    ws.sheet_properties.tabColor = '8E44AD'

# ─── Main ────────────────────────────────────────────────────────────────────
def to_frame(data):
    df = pd.DataFrame([{**{k: r.get(k) for k in FIELDS}, 'data': pd.Timestamp(d)} for d, r in data]).set_index('data')
    for k in FIELDS:
        if k != 'dir_dominant':
            df[k] = pd.to_numeric(df[k], errors='coerce')
    return df

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(__file__), '..', '..'))
    ap.add_argument('--updated', default=None)
    o = ap.parse_args()
    data = load(o.repo)
    df = to_frame(data)
    tmp = tempfile.mkdtemp(prefix='riudoms_')
    wb = Workbook()
    wb.active.title = 'Portada'
    a, b = 5, 4 + len(data)
    ctx = ST.Ctx(SD, a, b)
    months = sorted({(d.year, d.month) for d, r in data if r['font']})
    years = sorted({y for y, _ in months})
    rm = build_mensual(wb, ctx, months)
    build_anual(wb, ctx, years, data)
    build_clima(wb, ctx, data, rm)
    ynames = [build_year(wb, ctx, y, data, df, tmp) for y in reversed(years)]
    build_records(wb, a, b)
    build_top(wb, a, b, months, rm)
    build_serie(wb, data)
    build_graphs(wb, df, tmp)
    build_dict(wb)
    mnames = []
    for y, m in months:
        days = [(d, r) for d, r in data if d.year == y and d.month == m]
        mnames.append(build_month(wb, y, m, days, df, tmp))
    order = (['Portada', 'Rècords i extrems', 'Resum mensual', 'Resum anual', 'Climatologia'] + ynames +
             ['Gràfics', 'TOP 10', 'Sèrie diària', 'Diccionari'] + list(reversed(mnames)))
    wb._sheets = [wb[n] for n in order]
    updated = o.updated or dt.datetime.now().strftime('%d/%m/%Y %H:%M')
    desc = {'Rècords i extrems': 'Valors més extrems de tota la sèrie, ratxes i avís de nou rècord',
            'Resum mensual': 'Cada mes: mitjanes, medianes, percentils, extrems, llindars i índexs',
            'Resum anual': 'Cada any natural, el total de la sèrie i l\'any hidrològic',
            'Climatologia': 'Per mes de l\'any i per estacions, tots els anys junts',
            'Gràfics': 'Gràfics de tota la sèrie: evolució, comparació d\'anys, distribucions, vent',
            'TOP 10': 'Els 10 dies més extrems, rànquing de mesos i explorador mensual',
            'Sèrie diària': 'Base de dades: un dia per fila',
            'Diccionari': 'Definició de variables i incidències de qualitat'}
    for yn in ynames: desc[yn] = f'Els 12 mesos de l\'{yn.lower()} i el total anual, amb gràfics'
    idx = [(n, desc[n]) for n in order[1:5 + len(ynames) + 4]]
    idx.append((f'{mnames[-1]} … {mnames[0]}', 'Un full per mes (del més recent al més antic) amb dades diàries, extrems i gràfic'))
    build_cover(wb, a, b, idx, updated)
    ws = wb['Portada']; ws.cell(26 + len(idx) - 1, 2).hyperlink = f"#'{mnames[-1]}'!A1"
    for w in wb.worksheets:
        w.page_setup.orientation = 'landscape'
        w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True
    wb.save(o.out)
    print(f'OK {o.out}: {len(data)} dies, {len(months)} mesos, darrer dia {data[-1][0]}')

if __name__ == '__main__':
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
