"""
Taules estadístiques (fórmules) per a estudis climàtics: mitjanes, medianes,
desviació estàndard, percentils, extrems amb data, llindars i índexs.

Cada fila d'una taula és un "filtre" sobre la Sèrie diària: una columna clau
(any, clau de mes, mes natural, estació, any hidrològic) igual a un valor, o
tota la sèrie. Totes les cel·les són fórmules: si canvien les dades, canvien
els resultats.
"""
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import Rule
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.utils import get_column_letter as L

FONT = 'Arial'
NAVY, INK, MUTED = '1F3864', '262626', '7F7F7F'
thin = Side(style='thin', color='D9D9D9')
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
CENTER = Alignment(horizontal='center', vertical='center', wrap_text=True)
LEFT = Alignment(horizontal='left', vertical='center', wrap_text=True)

HI_MAX = DifferentialStyle(font=Font(name=FONT, bold=True, color='B03A2E'), fill=PatternFill('solid', start_color='FADBD8', end_color='FADBD8'))
HI_MIN = DifferentialStyle(font=Font(name=FONT, bold=True, color='1B4F72'), fill=PatternFill('solid', start_color='D6EAF8', end_color='D6EAF8'))

CARDS = '{"N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSO","SO","OSO","O","ONO","NO","NNO"}'

GROUPS = {
    'T': ('TEMPERATURA (ºC)', 'C0392B', 'FBE5E1'),
    'P': ('PRECIPITACIÓ (mm)', '2E75B6', 'DDEBF7'),
    'V': ('VENT (km/h)', '7D6608', 'FFF2CC'),
    'B': ('HUMITAT (%) I PRESSIÓ (hPa)', '5D6D7E', 'EDEDED'),
    'I': ('ÍNDEXS CLIMÀTICS (dies · graus-dia)', 'AF601A', 'FAE5D3'),
    'D': ('COMPARACIÓ', '6C3483', 'EBDEF0'),
}

# (id, capçalera, grup, tipus, columna Sèrie diària, paràmetre, format, ressaltat)
SPEC = [
    ('n',      'Dies amb\ndades',            'T', 'n',      'E', None, '0',         None),
    ('cov',    'Cobertura',                  'T', 'cov',    'E', None, '0%',        None),
    ('tmed',   'Tmitjana\nmitjana',          'T', 'avg',    'G', None, '0.0',       'both'),
    ('tmed_md','Tmitjana\nmediana',          'T', 'med',    'G', None, '0.0',       'both'),
    ('tmed_sd','Desv. est.\nTmitjana',       'T', 'std',    'G', None, '0.0',       'both'),
    ('tx',     'Mitjana\nTmàx',              'T', 'avg',    'E', None, '0.0',       'both'),
    ('tx_md',  'Mediana\nTmàx',              'T', 'med',    'E', None, '0.0',       'both'),
    ('tx_p90', 'P90\nTmàx',                  'T', 'pct',    'E', 0.9,  '0.0',       'both'),
    ('tx_abs', 'Tmàx\nabsoluta',             'T', 'max',    'E', None, '0.0',       'both'),
    ('tx_d',   'Dia\nTmàx abs.',             'T', 'dmax',   'E', 'tx_abs', 'dd/mm/yy', None),
    ('tn',     'Mitjana\nTmín',              'T', 'avg',    'F', None, '0.0',       'both'),
    ('tn_md',  'Mediana\nTmín',              'T', 'med',    'F', None, '0.0',       'both'),
    ('tn_p10', 'P10\nTmín',                  'T', 'pct',    'F', 0.1,  '0.0',       'both'),
    ('tn_abs', 'Tmín\nabsoluta',             'T', 'min',    'F', None, '0.0',       'both'),
    ('tn_d',   'Dia\nTmín abs.',             'T', 'dmin',   'F', 'tn_abs', 'dd/mm/yy', None),
    ('amp',    'Amplitud\nmitjana',          'T', 'avg',    'T', None, '0.0',       'both'),
    ('pr',     'Total\n(mm)',                'P', 'sum',    'J', None, '0.0',       'both'),
    ('pr_d0',  'Dies de\npluja (>0)',        'P', 'gt',     'J', 0,    '0',         'both'),
    ('pr_d1',  'Dies\n≥1 mm',                'P', 'ge',     'J', 1,    '0',         'both'),
    ('pr_d10', 'Dies\n≥10 mm',               'P', 'ge',     'J', 10,   '0',         'max'),
    ('pr_d30', 'Dies\n≥30 mm',               'P', 'ge',     'J', 30,   '0',         'max'),
    ('pr_max', 'Màx.\nen 1 dia',             'P', 'max',    'J', None, '0.0',       'max'),
    ('pr_dd',  'Dia\nmàx. pluja',            'P', 'dmax',   'J', 'pr_max', 'dd/mm/yy', None),
    ('pr_int', 'Intensitat\nmàx. (mm/h)',    'P', 'max',    'K', None, '0.0',       'max'),
    ('w_avg',  'Velocitat\nmitjana',         'V', 'avg',    'M', None, '0.0',       'both'),
    ('w_gust', 'Ratxa\nmàxima',              'V', 'max',    'L', None, '0.0',       'both'),
    ('w_gd',   'Dia\nratxa màx.',            'V', 'dmax',   'L', 'w_gust', 'dd/mm/yy', None),
    ('w_dir',  'Direcció\ndominant',         'V', 'mode',   'O', None, '@',         None),
    ('hr',     'HR\nmitjana',                'B', 'pair',   'HI', None, '0',        'both'),
    ('hr_min', 'HR mín.\nabsoluta',          'B', 'min',    'I', None, '0',         'both'),
    ('p_avg',  'Pressió\nmitjana',           'B', 'pair',   'PQ', None, '0.0',      'both'),
    ('p_max',  'Pressió\nmàxima',            'B', 'max',    'P', None, '0.0',       'max'),
    ('p_min',  'Pressió\nmínima',            'B', 'min',    'Q', None, '0.0',       'min'),
    ('i_su',   'Dies d\'estiu\nTmàx ≥25',    'I', 'ge',     'E', 25,   '0',         'max'),
    ('i_30',   'Dies de calor\nTmàx ≥30',    'I', 'ge',     'E', 30,   '0',         'max'),
    ('i_35',   'Calor intensa\nTmàx ≥35',    'I', 'ge',     'E', 35,   '0',         'max'),
    ('i_tr',   'Nits tropicals\nTmín ≥20',   'I', 'ge',     'F', 20,   '0',         'max'),
    ('i_fd',   'Dies de gelada\nTmín ≤0',    'I', 'le',     'F', 0,    '0',         'max'),
    ('i_hdd',  'Graus-dia\ncalefacció (18)', 'I', 'hdd',    'G', 18,   '0',         'both'),
    ('i_cdd',  'Graus-dia\nrefrig. (21)',    'I', 'cdd',    'G', 21,   '0',         'both'),
    ('d_t',    'Δ Tmitjana vs\nany anterior','D', 'delta',  None, 'tmed', '+0.0;-0.0;0.0', None),
    ('d_p',    'Δ Precip. vs\nany anterior', 'D', 'delta',  None, 'pr',   '+0.0;-0.0;0.0', None),
]

class Ctx:
    """Rangs de la Sèrie diària."""
    def __init__(self, sd, a, b):
        self.sd, self.a, self.b = sd, a, b
    def r(self, col):
        return f"{self.sd}!${col}${self.a}:${col}${self.b}"

def formulas(ctx, cond_col, cond_val, spec, cellref, days=None):
    """Retorna (fórmula, és_matricial) per a una cel·la.
    cond_col/cond_val: filtre (None = tota la sèrie). cellref(id) → adreça d'una altra cel·la de la fila."""
    sid, _, _, kind, col, par, _, _ = spec
    C = f'({ctx.r(cond_col)}={cond_val})' if cond_col else '1'
    A = ctx.r('A')
    if kind == 'delta':
        return None, False
    if kind == 'n':
        return f'=SUMPRODUCT({C}*({ctx.r("E")}<>""))', False
    if kind == 'cov':
        return f'=IFERROR({cellref("n")}/{days},"—")', False
    if kind == 'mode':
        if cond_col:
            cnt = f'COUNTIFS({ctx.r(cond_col)},{cond_val},{ctx.r(col)},{CARDS})'
        else:
            cnt = f'COUNTIF({ctx.r(col)},{CARDS})'
        return f'=IF(MAX({cnt})=0,"—",INDEX({CARDS},MATCH(MAX({cnt}),{cnt},0)))', True
    if kind == 'pair':
        c1, c2 = ctx.r(col[0]), ctx.r(col[1])
        n = f'(SUMPRODUCT({C}*({c1}<>""))+SUMPRODUCT({C}*({c2}<>"")))'
        return f'=IF({n}=0,"—",(SUMPRODUCT({C}*({c1}<>""),{c1})+SUMPRODUCT({C}*({c2}<>""),{c2}))/{n})', False
    R = ctx.r(col)
    NZ = f'({R}<>"")'
    M = f'{C}*{NZ}'
    N = f'SUMPRODUCT({M})'
    if kind in ('dmax', 'dmin'):
        v = cellref(par)
        return f'=IFERROR(INDEX({A},MATCH(1,{M}*({R}={v}),0)),"—")', True
    if kind == 'sum':
        return f'=IF({N}=0,"—",SUMPRODUCT({M},{R}))', False
    if kind in ('gt', 'ge', 'le'):
        op = {'gt': '>', 'ge': '>=', 'le': '<='}[kind]
        return f'=IF({N}=0,"—",SUMPRODUCT({M}*({R}{op}{par})))', False
    if kind == 'hdd':
        return f'=IF({N}=0,"—",SUMPRODUCT({M}*(({par}-{R})>0),({par}-{R})))', False
    if kind == 'cdd':
        return f'=IF({N}=0,"—",SUMPRODUCT({M}*(({R}-{par})>0),({R}-{par})))', False
    fn = {'avg': 'AVERAGE', 'med': 'MEDIAN', 'max': 'MAX', 'min': 'MIN', 'std': 'STDEV', 'pct': 'PERCENTILE'}[kind]
    inner = f'IF({M},{R})'
    expr = f'{fn}({inner},{par})' if kind == 'pct' else f'{fn}({inner})'
    need = 2 if kind == 'std' else 1
    return f'=IF({N}<{need},"—",{expr})', True

def table(ws, ctx, top, left, rows, spec_ids, label_head='Període', key_header=None,
          highlight=True, total_rows=(), label_width=16, delta_key_col=None, group_header=True):
    """Escriu una taula. rows: llista de dicts {label, cond_col, cond_val, days, key}.
    Retorna {id: lletra de columna} i la fila final."""
    specs = [s for s in SPEC if s[0] in spec_ids]
    cols = {}
    c = left
    ws.cell(top + 1, c, label_head)
    lab_col = c; c += 1
    if key_header:
        ws.cell(top + 1, c, key_header); cols['_key'] = L(c); c += 1
    for s in specs:
        cols[s[0]] = L(c); c += 1
    last_col = c - 1
    # capçaleres de grup
    if group_header:
        cur = None; start = None
        for s in specs + [None]:
            g = s[2] if s else None
            if g != cur:
                if cur is not None:
                    name, col, _ = GROUPS[cur]
                    a, b = start, cols[prev]
                    ws[f'{a}{top}'] = name
                    if a != b: ws.merge_cells(f'{a}{top}:{b}{top}')
                    cell = ws[f'{a}{top}']
                    cell.font = Font(name=FONT, bold=True, size=9, color='FFFFFF'); cell.alignment = CENTER
                    cell.fill = PatternFill('solid', start_color=col, end_color=col)
                cur = g; start = cols[s[0]] if s else None
            if s: prev = s[0]
    # capçaleres
    for cc in range(left, last_col + 1):
        h = ws.cell(top + 1, cc)
        if cc > lab_col and (not key_header or cc != lab_col + 1):
            h.value = next(s[1] for s in specs if cols[s[0]] == L(cc))
        h.font = Font(name=FONT, bold=True, size=8, color='FFFFFF')
        h.fill = PatternFill('solid', start_color=NAVY, end_color=NAVY); h.alignment = CENTER; h.border = BOX
    ws.row_dimensions[top + 1].height = 40
    # files
    r0 = top + 2
    for i, row in enumerate(rows):
        r = r0 + i
        lc = ws.cell(r, lab_col, row['label'])
        is_tot = i in total_rows
        lc.font = Font(name=FONT, bold=True, size=9, color=NAVY if is_tot else INK); lc.alignment = LEFT; lc.border = BOX
        if key_header:
            kc = ws[f'{cols["_key"]}{r}']; kc.value = row.get('key'); kc.number_format = '0'
            kc.font = Font(name=FONT, size=8, color=MUTED)
        for s in specs:
            ref = f'{cols[s[0]]}{r}'
            if s[3] == 'cov' and not row.get('days'):
                ws[ref] = '—'
            elif s[3] == 'delta':
                if delta_key_col and row.get('key'):
                    rngk = f'${cols["_key"]}${r0}:${cols["_key"]}${r0+len(rows)-1}'
                    rngv = f'${cols[s[5]]}${r0}:${cols[s[5]]}${r0+len(rows)-1}'
                    ws[ref] = f'=IFERROR({cols[s[5]]}{r}-INDEX({rngv},MATCH({cols["_key"]}{r}-100,{rngk},0)),"")'
                else:
                    ws[ref] = ''
            else:
                fo, arr = formulas(ctx, row['cond_col'], row['cond_val'], s, lambda sid: f'{cols[sid]}{r}', row.get('days'))
                ws[ref] = ArrayFormula(ref, fo) if arr else fo
            cell = ws[ref]
            cell.number_format = s[6]; cell.font = Font(name=FONT, size=9, bold=is_tot); cell.alignment = CENTER; cell.border = BOX
            if is_tot: cell.fill = PatternFill('solid', start_color='EAF0F8', end_color='EAF0F8')
            elif i % 2: cell.fill = PatternFill('solid', start_color='F7F9FC', end_color='F7F9FC')
        if is_tot:
            lc.fill = PatternFill('solid', start_color='EAF0F8', end_color='EAF0F8')
    r_end = r0 + len(rows) - 1
    # ressaltat d'extrems (només files que no són totals)
    if highlight:
        body = [r0 + i for i in range(len(rows)) if i not in total_rows]
        if len(body) >= 2:
            # trams continus
            segs, s0 = [], body[0]
            for a, b in zip(body, body[1:] + [None]):
                if b != a + 1:
                    segs.append((s0, a)); s0 = b
            for s in specs:
                if not s[7]: continue
                for a, b in segs:
                    rg = f'{cols[s[0]]}{a}:{cols[s[0]]}{b}'
                    if s[7] in ('both', 'max'):
                        ws.conditional_formatting.add(rg, Rule(type='top10', rank=1, dxf=HI_MAX))
                    if s[7] in ('both', 'min'):
                        ws.conditional_formatting.add(rg, Rule(type='top10', rank=1, bottom=True, dxf=HI_MIN))
    ws.column_dimensions[L(lab_col)].width = label_width
    for s in specs:
        ws.column_dimensions[cols[s[0]]].width = 9.5 if not s[6].startswith('dd') else 9.8
    if key_header:
        ws.column_dimensions[cols['_key']].hidden = True
    return cols, r_end
