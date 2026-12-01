"""Build MarketLens seed-round model (Spanish) with openpyxl.

Rules from the FIN506 feedback:
- every input lives once in Inputs, with its source in one grey italic column;
- calculations link their inputs next to them (green) and never pull another tab
  inside a formula; the annual P&L links annual totals computed in Mensual;
- company name row 1, file description row 2, tab name row 3, blank row between
  sections; cash flow under the P&L; legend with one cell per format.
"""
from __future__ import annotations

import sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

OUT = sys.argv[1] if len(sys.argv) > 1 else "MarketLens_Modelo_Financiero.xlsx"
YEARS = list(range(2027, 2034))          # 7 years: the P&L must show the year we make money
NY, NM = len(YEARS), len(YEARS) * 12

FONT = "Arial"
BLUE, GREEN, BLACK, GREY = "0000FF", "008000", "000000", "808080"
YELLOW = PatternFill("solid", fgColor="FFFF00")
HEAD_FILL = PatternFill("solid", fgColor="F2F2F2")
THIN = Side(style="thin", color="BFBFBF")

NUM = '#,##0;(#,##0);"-"'
NUM2 = '#,##0.00;(#,##0.00);"-"'
PCT = '0.0%;(0.0%);"-"'
PCT2 = '0.00%;(0.00%);"-"'
MULT = '0.0"x"'
USD = '#,##0.00;(#,##0.00);"-"'

wb = Workbook()
wb.remove(wb.active)


def font(color=BLACK, bold=False, italic=False, size=10):
    return Font(name=FONT, color=color, bold=bold, italic=italic, size=size)


def header(ws, tab_title):
    ws["A1"] = "MarketLens"; ws["A1"].font = font(bold=True, size=14)
    ws["A2"] = "Modelo de ronda semilla"; ws["A2"].font = font(size=11)
    ws["A3"] = tab_title; ws["A3"].font = font(color=GREY, italic=True)
    ws.sheet_view.showGridLines = False


def section(ws, row, text, ncols=4):
    c = ws.cell(row, 1, text); c.font = font(bold=True)
    for col in range(1, ncols + 1):
        ws.cell(row, col).fill = HEAD_FILL
        ws.cell(row, col).border = Border(bottom=THIN)


def put(ws, row, col, value, kind="formula", fmt=None, bold=False):
    """kind: input | lever | formula | link | label | source"""
    c = ws.cell(row, col, value)
    if kind == "input":
        c.font = font(BLUE, bold)
    elif kind == "lever":
        c.font = font(BLUE, bold); c.fill = YELLOW
    elif kind == "link":
        c.font = font(GREEN, bold)
    elif kind == "source":
        c.font = font(GREY, italic=True, size=8)
        c.alignment = Alignment(wrap_text=False)
    else:
        c.font = font(BLACK, bold)
    if fmt:
        c.number_format = fmt
    return c


# ---------------------------------------------------------------- Inputs
I = {}          # key -> absolute ref "Inputs!$B$n"
UNSOURCED = []  # keys of inputs without a source (ranked later)
ws = wb.create_sheet("Inputs")
header(ws, "Inputs")
ws["A5"] = "Leyenda"; ws["A5"].font = font(bold=True)
put(ws, 5, 2, "Input", "input"); put(ws, 5, 3, "Palanca clave", "lever")
put(ws, 5, 4, "Fórmula", "formula"); put(ws, 5, 5, "Vínculo", "link")
for col, w in zip("ABCDE", (46, 14, 12, 12, 12)):
    ws.column_dimensions[col].width = w
ws.column_dimensions["F"].width = 110
put(ws, 7, 1, "Concepto", bold=True); put(ws, 7, 2, "Valor", bold=True); put(ws, 7, 3, "Unidad", bold=True)
put(ws, 7, 6, "Fuente", bold=True)

row = 8
INPUTS = [
    ("Precios y clientes", None),
    ("p_basic", "Precio Básico (IVA incluido)", 249, "MXN/mes", NUM, "input", "App MarketLens, página Planes (/#planes), consultada 30/11/2026"),
    ("p_int", "Precio Intermedio (IVA incluido)", 499, "MXN/mes", NUM, "input", "App MarketLens, página Planes (/#planes), consultada 30/11/2026"),
    ("p_adv", "Precio Avanzado (IVA incluido)", 999, "MXN/mes", NUM, "input", "App MarketLens, página Planes (/#planes), consultada 30/11/2026"),
    ("m_basic", "Mezcla Básico", 0.60, "% de pagos", PCT, "lever", None),
    ("m_int", "Mezcla Intermedio", 0.30, "% de pagos", PCT, "input", None),
    ("m_adv", "Mezcla Avanzado", 0.10, "% de pagos", PCT, "input", None),
    ("iva", "IVA", 0.16, "%", PCT, "input", "Ley del IVA, art. 1 (tasa 16%); precios con IVA incluido: LFPC art. 7 Bis"),
    ("isr", "ISR personas morales", 0.30, "%", PCT, "input", "Ley del ISR, art. 9"),
    ("s2p", "Conversión registro → pago", 0.06, "%", PCT, "lever",
     "ChartMogul, SaaS Conversion Report: freemium 3–5% = bueno, mediana de todos los productos 8% (chartmogul.com/reports/saas-conversion-report)"),
    ("churn", "Cancelación mensual de clientes de pago", 0.06, "%", PCT, "lever",
     "ChartMogul benchmarks 2026: 5.6% mensual; Recurly B2C: 6.5% mensual (recurly.com/research/churn-rate-benchmarks)"),
    ("free_ret", "Retención mensual de usuarios gratuitos activos", 0.40, "%", PCT, "input", None),
    (None, None),
    ("Adquisición", None),
    ("ad0", "Publicidad en redes: presupuesto mensual 2027", 10000, "MXN/mes", NUM, "input", None),
    ("adg", "Publicidad: aumento anual del presupuesto", 0.10, "%", PCT, "input", None),
    ("cpc", "Publicidad: costo por clic", 0.86, "USD/clic", USD, "input",
     "WordStream, Facebook Ads Benchmarks 2026: CPC de tráfico Finanzas y Seguros USD 0.86 (wordstream.com/blog/facebook-ads-benchmarks-2026)"),
    ("ctr", "Publicidad: clics / impresiones", 0.0146, "%", PCT2, "input",
     "WordStream, Facebook Ads Benchmarks 2026: CTR de tráfico Finanzas y Seguros 1.46%"),
    ("c2s", "Publicidad: clic → registro", 0.058, "%", PCT, "input",
     "Unbounce, Conversion Benchmark Report: páginas de finanzas 5.8% (unbounce.com/conversion-benchmark-report/finance-insurance-conversion-rate)"),
    ("seo0", "Contenido/SEO: costo mensual 2027", 15000, "MXN/mes", NUM, "input", None),
    ("seocg", "Contenido/SEO: aumento anual del costo", 0.20, "%", PCT, "input", None),
    ("seov0", "Contenido/SEO: visitas mensuales 2027", 5000, "visitas", NUM, "input", None),
    ("seovg", "Contenido/SEO: aumento anual de visitas", 0.70, "%", PCT, "lever", None),
    ("seo_s", "Contenido/SEO: visita → registro", 0.04, "%", PCT, "input", None),
    ("al0", "Alianzas universitarias: costo mensual 2027", 5000, "MXN/mes", NUM, "input", None),
    ("alcg", "Alianzas: aumento anual del costo", 0.20, "%", PCT, "input", None),
    ("alv0", "Alianzas: visitas mensuales 2027", 2000, "visitas", NUM, "input", None),
    ("alvg", "Alianzas: aumento anual de visitas", 0.60, "%", PCT, "lever", None),
    ("al_s", "Alianzas: visita → registro", 0.05, "%", PCT, "input", None),
    (None, None),
    ("Costos", None),
    ("fx", "Tipo de cambio FIX", 19.7268, "MXN/USD", '0.0000', "input",
     "Banxico, tipo de cambio FIX del 30/11/2026 (banxico.org.mx/tipcamb/tipCamMIAction.do)"),
    ("td_plan", "Twelve Data Venture (datos con despliegue externo)", 149, "USD/mes", USD, "input",
     "Twelve Data, Business pricing, plan Venture con 'External display', consultado 30/11/2026 (twelvedata.com/pricing-business)"),
    ("td_us", "Twelve Data: derechos de distribución externa EE. UU. (CSV)", 2400, "USD/año", NUM, "input",
     "Twelve Data, Business pricing: add-on US Equities de distribución externa desde USD 2,400/año, consultado 30/11/2026"),
    ("td_mx", "Reserva: aprobación de datos de la BMV fuera de EE. UU.", 300, "USD/mes", USD, "input", None),
    ("mp", "Comisión Mercado Pago suscripciones (dinero en 10 días)", 0.0289, "% cobrado", PCT2, "input",
     "Mercado Pago México, Suscripciones: 2.89% + IVA en 10 días, consultado 30/11/2026 (mercadopago.com.mx/herramientas-para-vender/suscripciones)"),
    ("host", "Servidor y base de datos (Render Standard + espacio Pro)", 50, "USD/mes", USD, "input",
     "Render pricing: servicio Standard USD 25/mes y espacio de trabajo Pro USD 25/mes (render.com/pricing)"),
    ("sup", "Soporte e infraestructura por cliente de pago", 45, "MXN/mes", NUM, "input", None),
    ("freec", "Costo por usuario gratuito activo", 3, "MXN/mes", NUM, "input", None),
    ("pay0", "Nómina mensual 2027 (dos socios y apoyo externo)", 100000, "MXN/mes", NUM, "lever", None),
    ("payg", "Aumento anual de nómina", 0.12, "%", PCT, "input", None),
    ("adm0", "Contabilidad, legal y administración mensual 2027", 18000, "MXN/mes", NUM, "input", None),
    ("admg", "Aumento anual de administración", 0.10, "%", PCT, "input", None),
    ("sapi", "Constitución S.A.P.I. de C.V. (notario y registro)", 40000, "MXN", NUM, "input",
     "Praxium Consultores, costo de constituir una S.A.P.I.: MXN 25,000 a 50,000 en CDMX (praxiumconsultores.com/blog/cuanto-cuesta-constituir-sapi-notario)"),
    ("impi", "Registro de marca IMPI por clase (en línea)", 2813.77, "MXN/clase", NUM2, "input",
     "IMPI, tarifa 2026 de solicitud de marca: MXN 3,126.41 con IVA, 10% menos en Marca en Línea (elimparcial.com, 14/07/2026)"),
    ("impi_n", "Clases de marca a registrar (36 y 42)", 2, "clases", NUM, "input", "Clasificación de Niza: clase 36 (información financiera) y clase 42 (software como servicio)"),
    ("launch", "Lanzamiento: avisos legales, diseño y otros (único)", 70000, "MXN", NUM, "input", None),
    ("capex", "Equipo de cómputo (inicio)", 60000, "MXN", NUM, "input", None),
    ("life", "Vida útil del equipo", 36, "meses", NUM, "input", "Ley del ISR, art. 34 fr. VII: 30% anual para equipo de cómputo (≈ 3.3 años)"),
    ("buffer", "Colchón sobre el punto más bajo de caja", 0.20, "%", PCT, "input", None),
    (None, None),
    ("Valuación", None),
    ("illiq", "Descuento por iliquidez (empresa privada)", 0.30, "%", PCT, "input",
     "Damodaran, Private company valuation: descuento por iliquidez de 20–30% (pages.stern.nyu.edu/~adamodar/pdfiles/country/PvtCoValuations.pdf)"),
    ("vc_mult", "Múltiplo objetivo del inversionista (método VC)", 10, "x", MULT, "input",
     "Método VC: rondas semilla buscan 10x–30x (entrepreneurship.org, Valuation of pre-revenue companies: the VC method)"),
    ("retention", "Participación que conserva el inversionista tras rondas futuras", 0.60, "%", PCT, "input",
     "Método VC: retención de 42% (idea) a 84% (crecimiento) según etapa (entrepreneurship.org)"),
    ("sc_ref", "Pre-money promedio pre-semilla en Latinoamérica", 2150000, "USD", NUM, "input",
     "Equidam, Startup Valuation Delta H1 2025: Latinoamérica USD 2.1–2.2 M en pre-semilla (equidam.com/startup-valuation-delta)"),
    ("w_team", "Peso equipo", 0.30, "%", PCT, "input", "Bill Payne, Scorecard Valuation Methodology: 30/25/15/10/10/5/5"),
    ("w_opp", "Peso oportunidad", 0.25, "%", PCT, "input", "Bill Payne, Scorecard Valuation Methodology"),
    ("w_prod", "Peso producto", 0.15, "%", PCT, "input", "Bill Payne, Scorecard Valuation Methodology"),
    ("w_comp", "Peso competencia", 0.10, "%", PCT, "input", "Bill Payne, Scorecard Valuation Methodology"),
    ("w_mkt", "Peso ventas y canales", 0.10, "%", PCT, "input", "Bill Payne, Scorecard Valuation Methodology"),
    ("w_cap", "Peso necesidad de capital", 0.05, "%", PCT, "input", "Bill Payne, Scorecard Valuation Methodology"),
    ("w_oth", "Peso otros", 0.05, "%", PCT, "input", "Bill Payne, Scorecard Valuation Methodology"),
    ("s_team", "Score equipo (1.0 = promedio)", 0.65, "x", '0.00', "input", None),
    ("s_opp", "Score oportunidad", 0.70, "x", '0.00', "input", None),
    ("s_prod", "Score producto", 0.65, "x", '0.00', "input", None),
    ("s_comp", "Score competencia", 0.55, "x", '0.00', "input", None),
    ("s_mkt", "Score ventas y canales", 0.45, "x", '0.00', "input", None),
    ("s_cap", "Score necesidad de capital", 0.60, "x", '0.00', "input", None),
    ("s_oth", "Score otros", 0.65, "x", '0.00', "input", None),
    (None, None),
    ("Mercado y competencia", None),
    ("acc_pf", "Cuentas de personas físicas en casas de bolsa", 10080623, "cuentas", NUM, "input",
     "CNBV, mayo 2024, citado por BBVA México (bbva.mx/personas/noticias-inversiones/2024/la-inversion-como-elemento-clave-para-la-salud-financiera.html)"),
    ("acc_all", "Cuentas de inversión en casas de bolsa (todas)", 22300000, "cuentas", NUM, "input",
     "CNBV, septiembre 2025, citado por El CEO (elceo.com/mercados)"),
    ("app_share", "Adultos con cuenta abierta por internet o app no bancaria", 0.103, "%", PCT, "input",
     "INEGI, ENIF 2024, comunicado 49/25, gráfica 3 (2.7% en 2021)"),
    ("sam_share", "Cuentas que investigan activamente antes de invertir", 0.10, "%", PCT, "input", None),
    ("tv", "TradingView Essential (plan de pago más barato)", 12.95, "USD/mes", USD, "input",
     "PricingSaaS, TradingView 2026: Essential USD 12.95/mes; también tiene plan gratuito"),
    ("kf", "Koyfin Plus", 39.00, "USD/mes", USD, "input", "Koyfin pricing, Plus USD 39/mes; tiene plan gratuito (koyfin.com/pricing)"),
    ("fv", "Finviz Elite (mensual)", 39.50, "USD/mes", USD, "input", "Finviz Elite USD 39.50/mes; versión gratuita disponible (finviz.com/elite)"),
]
for item in INPUTS:
    if item == (None, None):
        row += 1
        continue
    if item[1] is None:
        section(ws, row, item[0], 6); row += 1
        continue
    key, label, value, unit, fmt, kind, source = item
    put(ws, row, 1, label, "label").font = font()
    put(ws, row, 2, value, kind, fmt)
    put(ws, row, 3, unit, "label").font = font(color=GREY)
    if source:
        put(ws, row, 6, source, "source")
    else:
        put(ws, row, 6, "Sin fuente: ver pestaña Sin fuente", "source")
        UNSOURCED.append(key)
    I[key] = f"Inputs!$B${row}"
    I[key + "_row"] = row
    I[key + "_label"] = label
    row += 1
ws.freeze_panes = "A8"


# ---------------------------------------------------------------- Mercado
ws = wb.create_sheet("Mercado")
header(ws, "Mercado")
ws.column_dimensions["A"].width = 52; ws.column_dimensions["B"].width = 18
section(ws, 5, "Tamaño de mercado", 2)
M = {}
rows = [
    ("acc", "Cuentas de personas físicas en casas de bolsa", f"={I['acc_pf']}", "link", NUM),
    ("arpu_y", "Ingreso neto anual por cliente (MXN)", None, None, NUM),  # filled after Unit economics exists (link)
    ("tam", "TAM: todas las cuentas pagando MarketLens (MXN/año)", "=B6*B7", "formula", NUM),
    ("sam_s", "Cuentas que investigan activamente", f"={I['sam_share']}", "link", PCT),
    ("sam", "SAM (MXN/año)", "=B8*B9", "formula", NUM),
    ("som_c", "Clientes de pago al cierre de 2033", None, None, NUM),
    ("som", "SOM 2033: ingreso neto (MXN/año)", None, None, NUM),
    ("som_s", "SOM como % del SAM", "=B12/B10", "formula", PCT2),
    ("blank", None, None, None, None),
]
r = 6
for key, label, f, kind, fmt in rows:
    if label:
        put(ws, r, 1, label, "label").font = font()
        if f:
            put(ws, r, 2, f, kind, fmt)
        M[key] = r
    r += 1
section(ws, 16, "Evidencia del problema", 2)
put(ws, 17, 1, "Adultos con cuenta abierta por internet o app (2024)", "label").font = font()
put(ws, 17, 2, f"={I['app_share']}", "link", PCT)
put(ws, 18, 1, "Cuentas de inversión en casas de bolsa (sep 2025)", "label").font = font()
put(ws, 18, 2, f"={I['acc_all']}", "link", NUM)


# ---------------------------------------------------------------- Mensual
ws = wb.create_sheet("Mensual")
header(ws, "Mensual")
ws.column_dimensions["A"].width = 46; ws.column_dimensions["B"].width = 12
FIRST = 3                      # first month column (C)
LAST = FIRST + NM - 1
ANN0 = LAST + 2                # first annual-total column (one blank column)
for c in range(FIRST, ANN0 + NY):
    ws.column_dimensions[L(c)].width = 11
ws.column_dimensions[L(LAST + 1)].width = 3
fc, lc = L(FIRST), L(LAST)

# timeline rows
R_YLBL, R_YIDX, R_MON, R_IDX = 5, 6, 7, 8
put(ws, R_YLBL, 1, "Año", bold=True); put(ws, R_YIDX, 1, "Año del modelo", "label").font = font(color=GREY)
put(ws, R_MON, 1, "Mes", bold=True); put(ws, R_IDX, 1, "Mes del modelo", "label").font = font(color=GREY)
put(ws, R_YLBL, 2, "Supuesto", bold=True)
for k in range(NM):
    c = FIRST + k
    put(ws, R_YLBL, c, str(YEARS[k // 12]), "input", bold=True).alignment = Alignment(horizontal="right")
    put(ws, R_YIDX, c, k // 12 + 1, "input").font = font(color=GREY)
    put(ws, R_MON, c, k % 12 + 1, "input", bold=True)
    put(ws, R_IDX, c, k + 1, "input").font = font(color=GREY)
for j, y in enumerate(YEARS):
    c = ANN0 + j
    put(ws, R_YLBL, c, f"Total {y}", bold=True).alignment = Alignment(horizontal="right")
    put(ws, R_YIDX, c, j + 1, "input").font = font(color=GREY)

R = {}  # row key -> row number
SUMMARY = []  # (key, agg)
row = 10


def drv(key, label, src_key, fmt):
    """Driver row: green link to the input in column B, months empty."""
    global row
    put(ws, row, 1, label, "label").font = font(color=GREY)
    if src_key:
        put(ws, row, 2, f"={I[src_key]}", "link", fmt)
    R[key] = row; row += 1


def calc(key, label, tmpl, fmt=NUM, agg="sum", bold=False):
    """Calculated row; tmpl uses {c} for this column, {p} for previous column, and {r_x} for rows."""
    global row
    put(ws, row, 1, label, "label").font = font(bold=bold)
    for k in range(NM):
        c = FIRST + k
        f = tmpl.format(c=L(c), p=L(c - 1), **{f"r_{n}": v for n, v in R.items()}, r_self=row)
        put(ws, row, c, f, "formula", fmt, bold)
    R[key] = row
    if agg:
        SUMMARY.append((key, agg, fmt, bold))
    row += 1


def sec(text):
    global row
    row += 1
    section(ws, row, text, ANN0 + NY - 1); row += 1


YI = f"{{c}}${R_YIDX}"   # year index of this column
sec("Publicidad en redes")
drv("ad0", "Presupuesto mensual 2027", "ad0", NUM)
drv("adg", "Aumento anual del presupuesto", "adg", PCT)
drv("cpc", "Costo por clic (USD)", "cpc", USD)
drv("fx", "Tipo de cambio", "fx", "0.0000")
drv("ctr", "Clics / impresiones", "ctr", PCT2)
drv("c2s", "Clic → registro", "c2s", PCT)
calc("ad", "Inversión", "=$B${r_ad0}*(1+$B${r_adg})^({c}$%d-1)" % R_YIDX)
calc("clicks", "Clics", "={c}{r_ad}/($B${r_cpc}*$B${r_fx})")
calc("impr", "Personas alcanzadas (impresiones)", "={c}{r_clicks}/$B${r_ctr}")
calc("s_ad", "Registros", "={c}{r_clicks}*$B${r_c2s}")

sec("Contenido / SEO")
drv("seo0", "Costo mensual 2027", "seo0", NUM)
drv("seocg", "Aumento anual del costo", "seocg", PCT)
drv("seov0", "Visitas mensuales 2027", "seov0", NUM)
drv("seovg", "Aumento anual de visitas", "seovg", PCT)
drv("seo_s", "Visita → registro", "seo_s", PCT)
calc("seo", "Inversión", "=$B${r_seo0}*(1+$B${r_seocg})^({c}$%d-1)" % R_YIDX)
calc("seov", "Personas alcanzadas (visitas)", "=$B${r_seov0}*(1+$B${r_seovg})^({c}$%d-1)" % R_YIDX)
calc("s_seo", "Registros", "={c}{r_seov}*$B${r_seo_s}")

sec("Alianzas universitarias")
drv("al0", "Costo mensual 2027", "al0", NUM)
drv("alcg", "Aumento anual del costo", "alcg", PCT)
drv("alv0", "Visitas mensuales 2027", "alv0", NUM)
drv("alvg", "Aumento anual de visitas", "alvg", PCT)
drv("al_s", "Visita → registro", "al_s", PCT)
calc("al", "Inversión", "=$B${r_al0}*(1+$B${r_alcg})^({c}$%d-1)" % R_YIDX)
calc("alv", "Personas alcanzadas (visitas)", "=$B${r_alv0}*(1+$B${r_alvg})^({c}$%d-1)" % R_YIDX)
calc("s_al", "Registros", "={c}{r_alv}*$B${r_al_s}")

sec("Clientes")
drv("s2p", "Conversión registro → pago", "s2p", PCT)
drv("churn", "Cancelación mensual", "churn", PCT)
drv("free_ret", "Retención mensual de usuarios gratuitos", "free_ret", PCT)
calc("signups", "Registros nuevos", "={c}{r_s_ad}+{c}{r_s_seo}+{c}{r_s_al}", bold=True)
calc("newpaid", "Altas de pago", "={c}{r_signups}*$B${r_s2p}", bold=True)
calc("start", "Clientes al inicio", "=N({p}%d)" % (row + 2), agg="first")   # previous month's closing row (defined next)
calc("cancel", "Cancelaciones", "={c}{r_start}*$B${r_churn}")
calc("close", "Clientes al cierre", "={c}{r_start}+{c}{r_newpaid}-{c}{r_cancel}", agg="last", bold=True)
calc("avg", "Clientes promedio", "=AVERAGE({c}{r_start},{c}{r_close})", agg="avg")
calc("free", "Usuarios gratuitos activos", "=N({p}{r_self})*$B${r_free_ret}+{c}{r_signups}-{c}{r_newpaid}", agg="last")
calc("acq", "Gasto de adquisición", "={c}{r_ad}+{c}{r_seo}+{c}{r_al}", bold=True)

sec("Ingresos")
drv("arpu_g", "Precio promedio con IVA (mezcla)", None, NUM2)  # placeholder, fixed below to Unit economics link
drv("iva", "IVA", "iva", PCT)
calc("gross", "Cobros con IVA", "={c}{r_avg}*$B${r_arpu_g}")
calc("net", "Ventas netas (sin IVA)", "={c}{r_gross}/(1+$B${r_iva})", bold=True)

sec("Costo de ingresos")
drv("mp", "Comisión Mercado Pago", "mp", PCT2)
drv("td_plan", "Twelve Data Venture (USD/mes)", "td_plan", USD)
drv("td_us", "Distribución externa EE. UU. (USD/año)", "td_us", NUM)
drv("td_mx", "Reserva datos BMV (USD/mes)", "td_mx", USD)
drv("host", "Servidor (USD/mes)", "host", USD)
drv("sup", "Soporte por cliente de pago", "sup", NUM)
drv("freec", "Costo por usuario gratuito", "freec", NUM)
calc("c_mp", "Comisión Mercado Pago", "={c}{r_gross}*$B${r_mp}")
calc("c_data", "Licencia de datos y derechos de CSV", "=($B${r_td_plan}+$B${r_td_us}/12+$B${r_td_mx})*$B${r_fx}")
calc("c_host", "Servidor", "=$B${r_host}*$B${r_fx}")
calc("c_sup", "Soporte clientes de pago", "={c}{r_avg}*$B${r_sup}")
calc("c_free", "Usuarios gratuitos", "={c}{r_free}*$B${r_freec}")
calc("cogs", "Costo de ingresos", "=SUM({c}{r_c_mp}:{c}{r_c_free})", bold=True)
calc("gp", "Utilidad bruta", "={c}{r_net}-{c}{r_cogs}", bold=True)

sec("Gastos operativos")
drv("pay0", "Nómina mensual 2027", "pay0", NUM)
drv("payg", "Aumento anual de nómina", "payg", PCT)
drv("adm0", "Administración mensual 2027", "adm0", NUM)
drv("admg", "Aumento anual de administración", "admg", PCT)
drv("sapi", "Constitución S.A.P.I.", "sapi", NUM)
drv("impi", "Marca IMPI por clase", "impi", NUM2)
drv("impi_n", "Clases de marca", "impi_n", NUM)
drv("launch", "Lanzamiento", "launch", NUM)
calc("o_acq", "Adquisición", "={c}{r_acq}")
calc("o_pay", "Nómina", "=$B${r_pay0}*(1+$B${r_payg})^({c}$%d-1)" % R_YIDX)
calc("o_adm", "Administración, contabilidad y legal", "=$B${r_adm0}*(1+$B${r_admg})^({c}$%d-1)" % R_YIDX)
calc("o_setup", "Constitución, marca y lanzamiento", "=IF({c}$%d=1,$B${r_sapi}+$B${r_impi}*$B${r_impi_n}+$B${r_launch},0)" % R_IDX)
calc("opex", "Total gastos operativos", "=SUM({c}{r_o_acq}:{c}{r_o_setup})", bold=True)
calc("ebitda", "EBITDA", "={c}{r_gp}-{c}{r_opex}", bold=True)

sec("Impuestos y caja")
drv("capex", "Equipo de cómputo", "capex", NUM)
drv("life", "Vida útil (meses)", "life", NUM)
drv("isr", "ISR", "isr", PCT)
calc("dep", "Depreciación", "=IF({c}$%d<=$B${r_life},$B${r_capex}/$B${r_life},0)" % R_IDX)
calc("ebt", "Utilidad antes de ISR", "={c}{r_ebitda}-{c}{r_dep}")
calc("ytd", "Utilidad antes de ISR acumulada del año", "=IF({c}$%d=1,{c}{r_ebt},N({p}{r_self})+{c}{r_ebt})" % R_MON, agg=None)
calc("loss0", "Pérdidas fiscales por amortizar al inicio del año", "=IF({c}$%d=1,N({p}%d),N({p}{r_self}))" % (R_MON, row + 2), agg=None)
calc("tax", "ISR (se paga en diciembre)", "=IF({c}$%d=12,MAX(0,{c}{r_ytd}-{c}{r_loss0})*$B${r_isr},0)" % R_MON)
calc("loss1", "Pérdidas fiscales al cierre", "=IF({c}$%d=12,MAX(0,{c}{r_loss0}-{c}{r_ytd}),{c}{r_loss0})" % R_MON, agg="last")
calc("ni", "Utilidad neta", "={c}{r_ebt}-{c}{r_tax}", bold=True)
calc("capex_m", "Inversión en equipo", "=IF({c}$%d=1,$B${r_capex},0)" % R_IDX)
calc("fcf", "Flujo de efectivo del mes", "={c}{r_ni}+{c}{r_dep}-{c}{r_capex_m}", bold=True)
calc("cash0", "Caja acumulada sin ronda", "=N({p}{r_self})+{c}{r_fcf}", agg="min", bold=True)
drv("raise", "Ronda semilla (MXN)", None, NUM)       # link to P&L anual, set below
calc("round", "Entrada de la ronda", "=IF({c}$%d=1,$B${r_raise},0)" % R_IDX)
calc("cash1", "Caja con ronda", "=N({p}{r_self})+{c}{r_fcf}+{c}{r_round}", agg="last", bold=True)

# fix the two driver rows that link to other model tabs
ws.cell(R["arpu_g"], 2).value = None
ws.cell(R["raise"], 2).value = None

# annual totals in Mensual (same-tab formulas)
rng = lambda r_: f"${fc}{r_}:${lc}{r_}"
yrng = f"${fc}${R_YIDX}:${lc}${R_YIDX}"
for key, agg, fmt, bold in SUMMARY:
    r_ = R[key]
    for j in range(NY):
        c = ANN0 + j
        col = f"{L(c)}${R_YIDX}"
        if agg == "sum":
            f = f"=SUMIF({yrng},{col},{rng(r_)})"
        elif agg == "avg":
            f = f"=AVERAGEIF({yrng},{col},{rng(r_)})"
        elif agg == "last":
            f = f"=INDEX({rng(r_)},{col}*12)"
        elif agg == "first":
            f = f"=INDEX({rng(r_)},({col}-1)*12+1)"
        elif agg == "min":
            f = f"=_xlfn.MINIFS({rng(r_)},{yrng},{col})"
        put(ws, r_, c, f, "formula", fmt, bold)
ws.freeze_panes = ws.cell(R_IDX + 1, FIRST)
MENSUAL_ANN = lambda key, j: f"Mensual!{L(ANN0 + j)}{R[key]}"


# ---------------------------------------------------------------- Unit economics
ws = wb.create_sheet("Unit economics")
header(ws, "Unit economics")
ws.column_dimensions["A"].width = 46
for col in "BCD":
    ws.column_dimensions[col].width = 16
section(ws, 5, "Precio promedio", 4)
put(ws, 6, 1, "Plan", bold=True); put(ws, 6, 2, "Precio con IVA", bold=True); put(ws, 6, 3, "Mezcla", bold=True); put(ws, 6, 4, "Ponderado", bold=True)
for i, (name, pk, mk) in enumerate([("Básico", "p_basic", "m_basic"), ("Intermedio", "p_int", "m_int"), ("Avanzado", "p_adv", "m_adv")]):
    r_ = 7 + i
    put(ws, r_, 1, name, "label").font = font()
    put(ws, r_, 2, f"={I[pk]}", "link", NUM)
    put(ws, r_, 3, f"={I[mk]}", "link", PCT)
    put(ws, r_, 4, f"=B{r_}*C{r_}", "formula", NUM2)
put(ws, 10, 1, "Total", bold=True); put(ws, 10, 3, "=SUM(C7:C9)", "formula", PCT, True); put(ws, 10, 4, "=SUM(D7:D9)", "formula", NUM2, True)
put(ws, 11, 1, "IVA", "label").font = font(); put(ws, 11, 2, f"={I['iva']}", "link", PCT)
put(ws, 12, 1, "Precio promedio sin IVA (ARPU neto mensual)", bold=True); put(ws, 12, 2, "=D10/(1+B11)", "formula", NUM2, True)
put(ws, 13, 1, "ARPU neto anual", "label").font = font(); put(ws, 13, 2, "=B12*12", "formula", NUM)

section(ws, 15, "Contribución por cliente", 4)
put(ws, 16, 1, "Comisión Mercado Pago", "label").font = font(); put(ws, 16, 2, f"={I['mp']}", "link", PCT2)
put(ws, 17, 1, "Soporte por cliente de pago", "label").font = font(); put(ws, 17, 2, f"={I['sup']}", "link", NUM)
put(ws, 18, 1, "Contribución mensual por cliente", bold=True); put(ws, 18, 2, "=B12-D10*B16-B17", "formula", NUM2, True)
put(ws, 19, 1, "Margen de contribución", "label").font = font(); put(ws, 19, 2, "=B18/B12", "formula", PCT)
put(ws, 20, 1, "Cancelación mensual", "label").font = font(); put(ws, 20, 2, f"={I['churn']}", "link", PCT)
put(ws, 21, 1, "Vida del cliente (meses)", "label").font = font(); put(ws, 21, 2, "=1/B20", "formula", '0.0')
put(ws, 22, 1, "LTV", bold=True); put(ws, 22, 2, "=B18*B21", "formula", NUM, True)

section(ws, 24, "Costo de adquisición (CAC)", 4)
put(ws, 25, 1, "Año", bold=True)
for j, y in enumerate(YEARS):
    ws.column_dimensions[L(2 + j)].width = 13
    put(ws, 25, 2 + j, str(y), bold=True).alignment = Alignment(horizontal="right")
    put(ws, 26, 2 + j, f"={MENSUAL_ANN('acq', j)}", "link", NUM)
    put(ws, 27, 2 + j, f"={MENSUAL_ANN('newpaid', j)}", "link", NUM)
    put(ws, 28, 2 + j, f"={L(2+j)}26/{L(2+j)}27", "formula", NUM, True)
    put(ws, 29, 2 + j, f"=$B$22/{L(2+j)}28", "formula", MULT)
    put(ws, 30, 2 + j, f"={L(2+j)}28/$B$18", "formula", '0.0')
put(ws, 26, 1, "Gasto de adquisición", "label").font = font()
put(ws, 27, 1, "Altas de pago", "label").font = font()
put(ws, 28, 1, "CAC combinado", bold=True)
put(ws, 29, 1, "LTV / CAC", "label").font = font()
put(ws, 30, 1, "Recuperación del CAC (meses)", "label").font = font()

section(ws, 32, "Por qué la publicidad pagada va limitada", 4)
put(ws, 33, 1, "Costo por clic (MXN)", "label").font = font(); put(ws, 33, 2, f"={I['cpc']}*{I['fx']}", "formula", NUM2)
put(ws, 34, 1, "Clic → registro", "label").font = font(); put(ws, 34, 2, f"={I['c2s']}", "link", PCT)
put(ws, 35, 1, "Registro → pago", "label").font = font(); put(ws, 35, 2, f"={I['s2p']}", "link", PCT)
put(ws, 36, 1, "CAC solo con publicidad", bold=True); put(ws, 36, 2, "=B33/B34/B35", "formula", NUM, True)
put(ws, 37, 1, "LTV / CAC solo con publicidad", "label").font = font(); put(ws, 37, 2, "=B22/B36", "formula", MULT)
# the CPC × FX formula above pulls Inputs twice; replace with explicit links to respect the rule
ws["B33"] = None
put(ws, 33, 1, "Costo por clic (USD)", "label").font = font(); put(ws, 33, 2, f"={I['cpc']}", "link", USD)
put(ws, 33, 3, f"={I['fx']}", "link", "0.0000"); put(ws, 33, 4, "=B33*C33", "formula", NUM2)
ws["B36"] = "=D33/B34/B35"

section(ws, 39, "Precios de la competencia (MXN/mes)", 4)
put(ws, 40, 1, "Producto", bold=True); put(ws, 40, 2, "USD/mes", bold=True); put(ws, 40, 3, "Tipo de cambio", bold=True); put(ws, 40, 4, "MXN/mes", bold=True)
for i, (name, k) in enumerate([("TradingView Essential", "tv"), ("Koyfin Plus", "kf"), ("Finviz Elite", "fv")]):
    r_ = 41 + i
    put(ws, r_, 1, name, "label").font = font()
    put(ws, r_, 2, f"={I[k]}", "link", USD)
    put(ws, r_, 3, f"={I['fx']}", "link", "0.0000")
    put(ws, r_, 4, f"=B{r_}*C{r_}", "formula", NUM)
put(ws, 44, 1, "MarketLens Básico (con IVA)", "label").font = font(); put(ws, 44, 4, "=B7", "formula", NUM)

# Mensual driver that needs the blended price: link (green) to Unit economics
wsM = wb["Mensual"]
put(wsM, R["arpu_g"], 2, "='Unit economics'!D10", "link", NUM2)
# Mercado tab links
wsK = wb["Mercado"]
put(wsK, M["arpu_y"], 2, "='Unit economics'!B13", "link", NUM)
put(wsK, M["som_c"], 2, f"={MENSUAL_ANN('close', NY - 1)}", "link", NUM)
put(wsK, M["som"], 2, f"={MENSUAL_ANN('net', NY - 1)}", "link", NUM)


# ---------------------------------------------------------------- P&L anual (+ flujo debajo)
ws = wb.create_sheet("P&L anual")
header(ws, "P&L anual")
ws.column_dimensions["A"].width = 44
for j in range(NY):
    ws.column_dimensions[L(2 + j)].width = 14
put(ws, 5, 1, "MXN", bold=True)
for j, y in enumerate(YEARS):
    put(ws, 5, 2 + j, str(y), bold=True).alignment = Alignment(horizontal="right")
P = {}


def pl_link(r_, label, key, fmt=NUM, bold=False):
    put(ws, r_, 1, label, "label").font = font(bold=bold)
    for j in range(NY):
        put(ws, r_, 2 + j, f"={MENSUAL_ANN(key, j)}", "link", fmt, bold)
    P[key] = r_


def pl_calc(r_, label, tmpl, fmt=NUM, bold=False, key=None):
    put(ws, r_, 1, label, "label").font = font(bold=bold)
    for j in range(NY):
        c = L(2 + j)
        put(ws, r_, 2 + j, tmpl.format(c=c), "formula", fmt, bold)
    if key:
        P[key] = r_


section(ws, 6, "Clientes", NY + 1)
pl_link(7, "Registros nuevos", "signups")
pl_link(8, "Altas de pago", "newpaid")
pl_link(9, "Cancelaciones", "cancel")
pl_link(10, "Clientes de pago al cierre", "close", bold=True)
pl_link(11, "Clientes promedio", "avg")

section(ws, 13, "Estado de resultados", NY + 1)
pl_link(14, "Cobros con IVA", "gross")
pl_link(15, "Ventas netas (sin IVA)", "net", bold=True)
pl_link(16, "Comisión Mercado Pago", "c_mp")
pl_link(17, "Licencia de datos y derechos de CSV", "c_data")
pl_link(18, "Servidor", "c_host")
pl_link(19, "Soporte clientes de pago", "c_sup")
pl_link(20, "Usuarios gratuitos", "c_free")
pl_calc(21, "Costo de ingresos", "=SUM({c}16:{c}20)", bold=True)
pl_calc(22, "Utilidad bruta", "={c}15-{c}21", bold=True, key="gp")
pl_calc(23, "Margen bruto", "=IF({c}15=0,0,{c}22/{c}15)", PCT)
pl_link(24, "Adquisición de clientes", "o_acq")
pl_link(25, "Nómina", "o_pay")
pl_link(26, "Administración, contabilidad y legal", "o_adm")
pl_link(27, "Constitución, marca y lanzamiento", "o_setup")
pl_calc(28, "Total gastos operativos", "=SUM({c}24:{c}27)", bold=True)
pl_calc(29, "EBITDA", "={c}22-{c}28", bold=True, key="ebitda")
pl_calc(30, "Margen EBITDA", "=IF({c}15=0,0,{c}29/{c}15)", PCT)
pl_link(31, "Depreciación", "dep")
pl_link(32, "ISR", "tax")
pl_calc(33, "Utilidad neta", "={c}29-{c}31-{c}32", bold=True, key="ni")
pl_link(34, "Pérdidas fiscales por amortizar al cierre", "loss1")

section(ws, 36, "Flujo de efectivo", NY + 1)
pl_calc(37, "Utilidad neta", "={c}33")
pl_calc(38, "Más: depreciación", "={c}31")
pl_link(39, "Menos: inversión en equipo", "capex_m")
pl_calc(40, "Flujo de efectivo operativo", "={c}37+{c}38-{c}39", bold=True)
pl_link(41, "Punto más bajo de caja en el año (sin ronda)", "cash0")
pl_link(42, "Caja al cierre (con ronda)", "cash1", bold=True)

section(ws, 44, "Ronda necesaria", NY + 1)
put(ws, 45, 1, "Punto más bajo de caja (sin ronda)", "label").font = font()
put(ws, 45, 2, f"=MIN(B41:{L(1 + NY)}41)", "formula", NUM)
put(ws, 46, 1, "Colchón", "label").font = font(); put(ws, 46, 2, f"={I['buffer']}", "link", PCT)
put(ws, 47, 1, "Ronda semilla", bold=True); put(ws, 47, 2, "=ROUND(-B45*(1+B46),-5)", "formula", NUM, True)
section(ws, 50, "Año en que la empresa gana dinero", NY + 1)
pl_calc(51, "Año si el EBITDA es positivo", '=IF({c}29>0,VALUE({c}5),9999)', '0')
pl_calc(52, "Año si la utilidad neta es positiva", '=IF({c}33>0,VALUE({c}5),9999)', '0')
put(ws, 48, 1, "Primer año con EBITDA positivo", bold=True)
put(ws, 48, 2, f'=IF(MIN(B51:{L(1+NY)}51)=9999,"Fuera del horizonte",MIN(B51:{L(1+NY)}51))', "formula", '0', True)
put(ws, 49, 1, "Primer año con utilidad neta positiva", bold=True)
put(ws, 49, 2, f'=IF(MIN(B52:{L(1+NY)}52)=9999,"Fuera del horizonte",MIN(B52:{L(1+NY)}52))', "formula", '0', True)
ws.freeze_panes = "B6"
put(wsM, R["raise"], 2, "='P&L anual'!B47", "link", NUM)


# ---------------------------------------------------------------- Multiplos
ws = wb.create_sheet("Multiplos")
header(ws, "Multiplos")
widths = (30, 10, 9, 16, 16, 16, 11, 11, 95)
for i, w in enumerate(widths):
    ws.column_dimensions[L(i + 1)].width = w
section(ws, 5, "Comparables listados (datos de proveedores de información financiera)", 9)
hdr = ["Empresa", "Ticker", "Moneda", "Valor empresa (M)", "Ventas 12m (M)", "EBITDA 12m (M)", "EV/Ventas", "EV/EBITDA", "Fuente"]
for i, h in enumerate(hdr):
    put(ws, 6, i + 1, h, bold=True)
COMPS = [
    ("FactSet", "FDS", "USD", 12606.1, 2476.3, 900.3),
    ("Morningstar", "MORN", "USD", 9948.6, 2621.2, 719.4),
    ("MSCI", "MSCI", "USD", 52263.0, 3432.4, 2018.5),
    ("Bolsa Mexicana de Valores", "BOLSAA", "MXN", 18608.5, 4475.9, 2016.4),
]
for i, (name, t, cur, ev, rev, eb) in enumerate(COMPS):
    r_ = 7 + i
    put(ws, r_, 1, name, "label").font = font(); put(ws, r_, 2, t, "label").font = font(); put(ws, r_, 3, cur, "label").font = font()
    put(ws, r_, 4, ev, "input", NUM2); put(ws, r_, 5, rev, "input", NUM2); put(ws, r_, 6, eb, "input", NUM2)
    put(ws, r_, 7, f"=D{r_}/E{r_}", "formula", MULT); put(ws, r_, 8, f"=D{r_}/F{r_}", "formula", MULT)
    put(ws, r_, 9, "Yahoo Finance, perfil de la empresa (valor empresa, ventas y EBITDA de 12 meses), consultado 30/11/2026", "source")
put(ws, 12, 1, "Mediana", bold=True)
put(ws, 12, 7, "=MEDIAN(G7:G10)", "formula", MULT, True); put(ws, 12, 8, "=MEDIAN(H7:H10)", "formula", MULT, True)
put(ws, 13, 1, "Por qué estas empresas", "label").font = font(bold=True)
put(ws, 14, 1, "Las cuatro venden datos de mercado y analítica por suscripción o licencia; la BMV vende los datos del mercado mexicano.", "label").font = font(color=GREY)


# ---------------------------------------------------------------- Valuacion
ws = wb.create_sheet("Valuacion")
header(ws, "Valuacion")
ws.column_dimensions["A"].width = 52
for col in "BCDE":
    ws.column_dimensions[col].width = 16
section(ws, 5, "1. Múltiplos de comparables (pre-money)", 5)
put(ws, 6, 1, "Ventas netas 2028 (primer año completo tras la ronda)", "label").font = font(); put(ws, 6, 2, "='P&L anual'!C15", "link", NUM)
put(ws, 7, 1, "EV/Ventas mediana de comparables", "label").font = font(); put(ws, 7, 2, "=Multiplos!G12", "link", MULT)
put(ws, 8, 1, "Descuento por iliquidez", "label").font = font(); put(ws, 8, 2, f"={I['illiq']}", "link", PCT)
put(ws, 9, 1, "Pre-money por comparables", bold=True); put(ws, 9, 2, "=B6*B7*(1-B8)", "formula", NUM, True)

section(ws, 11, "2. Método Venture Capital (pre-money, con dilución)", 5)
put(ws, 12, 1, "EBITDA 2033 (año de salida)", "label").font = font(); put(ws, 12, 2, f"='P&L anual'!{L(1+NY)}29", "link", NUM)
put(ws, 13, 1, "EV/EBITDA mediana de comparables", "label").font = font(); put(ws, 13, 2, "=Multiplos!H12", "link", MULT)
put(ws, 14, 1, "Valor de salida", "label").font = font(); put(ws, 14, 2, "=B12*B13", "formula", NUM)
put(ws, 15, 1, "Participación que conserva el inversionista", "label").font = font(); put(ws, 15, 2, f"={I['retention']}", "link", PCT)
put(ws, 16, 1, "Múltiplo objetivo del inversionista", "label").font = font(); put(ws, 16, 2, f"={I['vc_mult']}", "link", MULT)
put(ws, 17, 1, "Post-money hoy", "label").font = font(); put(ws, 17, 2, "=B14*B15/B16", "formula", NUM)
put(ws, 18, 1, "Ronda semilla", "label").font = font(); put(ws, 18, 2, "='P&L anual'!B47", "link", NUM)
put(ws, 19, 1, "Pre-money por método VC", bold=True); put(ws, 19, 2, "=B17-B18", "formula", NUM, True)

section(ws, 21, "3. Scorecard (pre-money)", 5)
for i, h in enumerate(["Factor", "Peso", "Score", "Ponderado"]):
    put(ws, 22, i + 1, h, bold=True)
SC = [("Equipo", "w_team", "s_team"), ("Oportunidad de mercado", "w_opp", "s_opp"), ("Producto", "w_prod", "s_prod"),
      ("Competencia", "w_comp", "s_comp"), ("Ventas y canales", "w_mkt", "s_mkt"), ("Necesidad de capital", "w_cap", "s_cap"), ("Otros", "w_oth", "s_oth")]
for i, (name, w, s) in enumerate(SC):
    r_ = 23 + i
    put(ws, r_, 1, name, "label").font = font()
    put(ws, r_, 2, f"={I[w]}", "link", PCT); put(ws, r_, 3, f"={I[s]}", "link", '0.00')
    put(ws, r_, 4, f"=B{r_}*C{r_}", "formula", '0.000')
put(ws, 30, 1, "Total", bold=True); put(ws, 30, 2, "=SUM(B23:B29)", "formula", PCT, True); put(ws, 30, 4, "=SUM(D23:D29)", "formula", '0.000', True)
put(ws, 31, 1, "Pre-money promedio pre-semilla Latinoamérica (USD)", "label").font = font(); put(ws, 31, 2, f"={I['sc_ref']}", "link", NUM)
put(ws, 32, 1, "Tipo de cambio", "label").font = font(); put(ws, 32, 2, f"={I['fx']}", "link", "0.0000")
put(ws, 33, 1, "Pre-money por Scorecard", bold=True); put(ws, 33, 2, "=D30*B31*B32", "formula", NUM, True)

section(ws, 35, "Resumen (todo en pre-money, MXN)", 5)
put(ws, 36, 1, "Comparables", "label").font = font(); put(ws, 36, 2, "=B9", "formula", NUM)
put(ws, 37, 1, "Venture Capital", "label").font = font(); put(ws, 37, 2, "=B19", "formula", NUM)
put(ws, 38, 1, "Scorecard", "label").font = font(); put(ws, 38, 2, "=B33", "formula", NUM)
put(ws, 39, 1, "Pre-money propuesta (promedio de los tres)", bold=True); put(ws, 39, 2, "=ROUND(AVERAGE(B36:B38),-5)", "formula", NUM, True)
put(ws, 40, 1, "Ronda semilla", "label").font = font(); put(ws, 40, 2, "=B18", "formula", NUM)
put(ws, 41, 1, "Post-money", "label").font = font(); put(ws, 41, 2, "=B39+B40", "formula", NUM)
put(ws, 42, 1, "Participación del inversionista", bold=True); put(ws, 42, 2, "=B40/B41", "formula", PCT, True)


# ---------------------------------------------------------------- Sin fuente (filled by sensitivity script)
ws = wb.create_sheet("Sin fuente")
header(ws, "Sin fuente")
ws.column_dimensions["A"].width = 6; ws.column_dimensions["B"].width = 56
for col in "CDE":
    ws.column_dimensions[col].width = 22
section(ws, 5, "Supuestos sin fuente, ordenados por cuánto mueven ventas y caja (cambio al subir cada uno 10%)", 5)
for i, h in enumerate(["#", "Supuesto", "Valor actual", "Ventas netas 2033", "Punto más bajo de caja", "Además mueve"]):
    put(ws, 6, i + 1, h, bold=True)
ws.column_dimensions["F"].width = 34
import os
if os.path.exists(OUT + ".sens.json"):
    import json as _json
    sens = _json.load(open(OUT + ".sens.json"))
    also = {"buffer": "Ronda semilla", "sam_share": "SAM (pestaña Mercado)"}
    for k in ("s_team", "s_opp", "s_prod", "s_comp", "s_mkt", "s_cap", "s_oth"):
        also[k] = "Valuación Scorecard"
    users = {"seov0", "seovg", "seo_s", "alv0", "alvg", "al_s", "free_ret", "ad0", "adg", "m_basic", "m_int", "m_adv"}
    sens.sort(key=lambda t: (t[0] not in users, -abs(t[4]), -abs(t[5])))
    for i, (key, label, r_in, v, d_rev, d_cash) in enumerate(sens):
        r_ = 7 + i
        put(ws, r_, 1, i + 1, "formula", '0')
        put(ws, r_, 2, label, "label").font = font()
        put(ws, r_, 3, f"={I[key]}", "link", ws.parent["Inputs"].cell(r_in, 2).number_format)
        put(ws, r_, 4, d_rev, "formula", NUM)
        put(ws, r_, 5, d_cash, "formula", NUM)
        put(ws, r_, 6, also.get(key, ""), "label").font = font(color=GREY)
    put(ws, 7 + len(sens) + 1, 2,
        "Cada cambio se calculó con este mismo archivo subiendo un supuesto 10% y dejando los demás igual (30/11/2026). Primero los que mueven usuarios.",
        "source")
wb.calculation.fullCalcOnLoad = True

wb.move_sheet("Mercado", offset=0)
order = ["Inputs", "Mercado", "Mensual", "P&L anual", "Unit economics", "Multiplos", "Valuacion", "Sin fuente"]
wb._sheets = [wb[n] for n in order]
wb.save(OUT)

import json
json.dump({"unsourced": [(k, I[k + "_label"], I[k + "_row"]) for k in UNSOURCED]},
          open(OUT + ".meta.json", "w"), ensure_ascii=False, indent=1)
print("saved", OUT, "unsourced", len(UNSOURCED))
