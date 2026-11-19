"""Comparable, printable historical MarketLens reports (MVP; no investment advice).

Only the assets explicitly requested are compared. Series are aligned on trading
dates shared by all selected instruments; a base of 100 starts on the first
shared date. No forecast or personalized recommendation is generated.
"""
from __future__ import annotations

from datetime import datetime
from html import escape
import math

import numpy as np
import pandas as pd

from analytics import comprehensive_risk_metrics


# Same palette and order as the web app's charts: each asset keeps its color
# everywhere (assigned by alphabetical order of the selected assets).
COLORS = ("#8aafff", "#ffb86b", "#4ce0b7", "#ff7aa8", "#c9a7ff")
DASHES = ("", "", "10 5", "3 5", "14 5 3 5")


def asset_color_index(report: dict, asset_name: str) -> int:
    ordered = sorted(item["asset"] for item in report["assets"])
    return ordered.index(asset_name) % len(COLORS)


def build_comparison_report(
    raw: pd.DataFrame, selected_assets: list[str], requested_start: str, requested_end: str,
    risk_free_rates: dict[str, float] | None = None, fx_notes: list[dict] | None = None,
) -> dict:
    """Create a deterministic, serializable report from observed market prices."""
    assets = list(dict.fromkeys(selected_assets))
    if not 2 <= len(assets) <= 3:
        raise ValueError("El informe comparativo requiere seleccionar 2 o 3 activos.")
    if not {"asset", "date"}.issubset(raw.columns):
        raise ValueError("Los datos no tienen las columnas necesarias.")

    series_by_asset: dict[str, pd.Series] = {}
    price_basis: dict[str, str] = {}
    currencies: dict[str, str | None] = {}
    for name in assets:
        subset = raw.loc[raw["asset"] == name].copy()
        if subset.empty:
            raise ValueError(f"No se encontraron datos para {name} en las fechas seleccionadas.")
        currencies[name] = _asset_currency(subset)
        subset["date"] = pd.to_datetime(subset["date"], errors="coerce")
        subset = subset.dropna(subset=["date"]).sort_values("date")
        selected = None
        for field in ("adj_close", "close"):
            if field not in subset.columns:
                continue
            values = pd.to_numeric(subset[field], errors="coerce")
            values = values.where(np.isfinite(values) & (values > 0))
            if values.notna().sum() >= 2:
                selected = pd.Series(values.values, index=subset["date"]).dropna()
                price_basis[name] = field
                break
        if selected is None:
            raise ValueError(f"No hay suficientes precios válidos para {name}.")
        series_by_asset[name] = selected[~selected.index.duplicated(keep="last")]

    prices = pd.concat(series_by_asset, axis=1, join="inner").dropna().sort_index()
    if len(prices) < 2:
        raise ValueError(
            "Los activos no tienen al menos dos fechas con precios coincidentes. "
            "Elige un periodo más amplio."
        )
    if prices.index[-1] == prices.index[0]:
        raise ValueError("El periodo coincidente es demasiado corto.")

    # Recalculate risk metrics on aligned observations for a fair comparison.
    long_form = (
        prices.stack().rename("close").rename_axis(index=["date", "asset"])
        .reset_index()
    )
    long_form["date"] = long_form["date"].dt.strftime("%Y-%m-%d")
    long_form["currency"] = long_form["asset"].map(currencies)
    risk_lookup = {
        metric["asset"]: metric
        for metric in comprehensive_risk_metrics(long_form, risk_free_rates=risk_free_rates)
    }

    normalized = prices.div(prices.iloc[0]).mul(100)
    columns = []
    for name in assets:
        info = risk_lookup.get(name, {})
        start_value = float(prices[name].iloc[0])
        end_value = float(prices[name].iloc[-1])
        columns.append({
            "asset": name,
            "currency": currencies[name],
            "price_basis": price_basis[name],
            "first_price": start_value,
            "last_price": end_value,
            "cumulative_return_pct": (end_value / start_value - 1) * 100,
            "cagr_pct": info.get("cagr_pct"),
            "annualized_volatility_pct": info.get("annualized_volatility_pct"),
            "max_drawdown_pct": info.get("max_drawdown_pct"),
            "sharpe_ratio": info.get("sharpe_ratio"),
            "observations": int(len(prices)),
        })

    winner = max(columns, key=lambda item: item["cumulative_return_pct"])
    least_volatile_candidates = [
        item for item in columns if item["annualized_volatility_pct"] is not None
    ]
    least_volatile = (
        min(least_volatile_candidates, key=lambda item: item["annualized_volatility_pct"])
        if least_volatile_candidates else None
    )
    return {
        "assets": columns,
        "requested_start": requested_start,
        "requested_end": requested_end,
        "actual_start": prices.index[0].date().isoformat(),
        "actual_end": prices.index[-1].date().isoformat(),
        "common_sessions": len(prices),
        "generated_at": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M"),
        "dates": [value.date().isoformat() for value in prices.index],
        "normalized": {name: normalized[name].tolist() for name in assets},
        "highest_return_asset": winner["asset"],
        "lowest_volatility_asset": least_volatile["asset"] if least_volatile else None,
        "short_sample": len(prices) < 30,
        "mixed_currencies": mixed_currencies(currencies.values()),
        "unknown_currency": any(value is None for value in currencies.values()),
        "risk_free_rates": {
            currency: rate for currency, rate in (risk_free_rates or {}).items()
            if currency in set(currencies.values())
        },
        "converted": [note for note in (fx_notes or []) if note.get("status") == "converted"],
    }


def _asset_currency(subset: pd.DataFrame) -> str | None:
    if "currency" not in subset.columns:
        return None
    values = subset["currency"].dropna().astype(str).str.strip().str.upper()
    values = values[values != ""]
    return values.iloc[0] if not values.empty else None


def mixed_currencies(currencies) -> bool:
    """True when the known quote currencies differ (e.g. MXN vs USD)."""
    known = {value for value in currencies if value}
    return len(known) > 1


def _pct(value: float | None, signed: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return "N/D"
    return f"{value:+.2f}%" if signed else f"{value:.2f}%"


def _num(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/D"
    return f"{value:.2f}"


def _chart_svg(report: dict) -> str:
    """Render compact, dependency-free SVG for the printable report."""
    width, height = 940, 330
    left, right, top, bottom = 64, 20, 20, 52
    x0, x1 = left, width - right
    y0, y1 = top, height - bottom
    values = [value for dataset in report["normalized"].values() for value in dataset]
    min_v, max_v = min(values), max(values)
    margin = max(3.0, (max_v - min_v) * 0.12)
    low, high = max(0.0, min_v - margin), max_v + margin
    if high <= low:
        high = low + 1
    n = len(report["dates"])

    def coord_x(idx: int) -> float:
        return x0 + (x1 - x0) * idx / (n - 1)

    def coord_y(value: float) -> float:
        return y1 - (value - low) / (high - low) * (y1 - y0)

    parts = [
        f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" '
        'aria-label="Evolución histórica de los activos, normalizada a 100 en la primera fecha común">',
        "<title>Evolución histórica comparada (base 100)</title>",
        '<rect width="940" height="330" rx="12" fill="#f7f9fc"/>',
    ]
    for step in range(5):
        value = low + (high - low) * step / 4
        y = coord_y(value)
        parts.append(
            f'<line x1="{x0}" x2="{x1}" y1="{y:.2f}" y2="{y:.2f}" stroke="#dfe5ee"/>'
            f'<text x="{x0-10}" y="{y+4:.2f}" fill="#6b7280" font-size="12" '
            f'text-anchor="end">{value:.0f}</text>'
        )
    if low <= 100 <= high:
        y = coord_y(100)
        parts.append(
            f'<line x1="{x0}" x2="{x1}" y1="{y:.2f}" y2="{y:.2f}" '
            'stroke="#65748b" stroke-dasharray="4 5" opacity=".6"/>'
        )
    tick_indices = sorted({0, (n - 1) // 2, n - 1})
    for idx in tick_indices:
        parts.append(
            f'<text x="{coord_x(idx):.2f}" y="{height-20}" text-anchor="middle" '
            f'font-size="12" fill="#667085">{escape(report["dates"][idx])}</text>'
        )
    # Draw at most 140 plotted points per series; statistics use all sessions.
    sample = list(range(0, n, max(1, int(math.ceil(n / 140)))))
    if sample[-1] != n - 1:
        sample.append(n - 1)
    for idx, asset in enumerate(report["assets"]):
        points = report["normalized"][asset["asset"]]
        coordinates = " ".join(
            f'{"M" if pos == 0 else "L"} {coord_x(i):.2f} {coord_y(points[i]):.2f}'
            for pos, i in enumerate(sample)
        )
        color_index = asset_color_index(report, asset["asset"])
        dash = f' stroke-dasharray="{DASHES[color_index]}"' if DASHES[color_index] else ""
        parts.append(
            f'<path d="{coordinates}" fill="none" stroke="{COLORS[color_index]}" stroke-width="2.6"{dash} '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
    parts.append("</svg>")
    return "".join(parts)


def render_report_html(report: dict, access: dict | None = None) -> str:
    """HTML report can be printed or saved as PDF directly from the browser.

    ``access`` follows the plan gates: ``returns`` (Basic+) shows cumulative
    return and CAGR; ``risk`` (Intermediate+) shows volatility, drawdown and
    Sharpe. Omitted means everything is shown (used by tests and demo mode).
    """
    access = access or {"returns": True, "risk": True}
    show_returns = bool(access.get("returns"))
    show_risk = bool(access.get("risk"))
    comparison_rows = []
    legend = []
    for idx, asset in enumerate(report["assets"]):
        name = escape(asset["asset"])
        if asset.get("currency"):
            name_label = f"{name} <small>({escape(asset['currency'])})</small>"
        else:
            name_label = name
        color = COLORS[asset_color_index(report, asset['asset'])]
        legend.append(
            f'<span class="legend-item"><i style="background:{color}"></i>{name_label}</span>'
        )
        cells = [f"<th scope='row'>{name_label}</th>"]
        if show_returns:
            cells.append(f"<td>{_pct(asset['cumulative_return_pct'], signed=True)}</td>")
            cells.append(f"<td>{_pct(asset['cagr_pct'], signed=True)}</td>")
        if show_risk:
            cells.append(f"<td>{_pct(asset['annualized_volatility_pct'])}</td>")
            cells.append(f"<td>{_pct(asset['max_drawdown_pct'], signed=True)}</td>")
            cells.append(f"<td>{_num(asset['sharpe_ratio'])}</td>")
        comparison_rows.append("<tr>" + "".join(cells) + "</tr>")

    header_cells = ["<th>Activo</th>"]
    if show_returns:
        header_cells += ["<th>Rendimiento</th>", "<th>CAGR anual</th>"]
    if show_risk:
        header_cells += ["<th>Volatilidad anual</th>", "<th>Caída máxima</th>", "<th>Sharpe (rf=0)</th>"]

    best = escape(report["highest_return_asset"])
    least = (
        escape(report["lowest_volatility_asset"])
        if report["lowest_volatility_asset"] else None
    )
    observations = int(report["common_sessions"])
    if show_returns:
        best_sentence = (
            f"<strong>{best}</strong> tuvo el mayor rendimiento acumulado de los activos seleccionados. "
            "Esto no significa que vaya a rendir más en el futuro."
        )
    else:
        best_sentence = "La gráfica muestra cómo evolucionó cada activo desde una base común de 100."
    if show_risk:
        risks = (
            f'<p>La menor volatilidad observada correspondió a <strong>{least}</strong>. '
            "Una menor volatilidad histórica no garantiza menores pérdidas futuras.</p>"
            if least else "<p>No hay suficientes observaciones para comparar volatilidad.</p>"
        )
    else:
        risks = ""
    locked = []
    if not show_returns:
        locked.append("rendimiento acumulado y CAGR (plan Básico o superior)")
    if not show_risk:
        locked.append("volatilidad, caída máxima y Sharpe (plan Intermedio o superior)")
    locked_note = (
        '<p class="note"><strong>Métricas de tu plan:</strong> este informe no incluye '
        + " ni ".join(locked) + ". Consulta la sección Planes para ver qué incluye cada plan.</p>"
        if locked else ""
    )
    short = (
        '<p class="warning"><strong>Muestra corta:</strong> menos de 30 sesiones comunes. '
        "Las estadísticas pueden ser muy inestables.</p>"
        if report["short_sample"] else ""
    )
    if report.get("mixed_currencies"):
        short += (
            '<p class="warning"><strong>Monedas distintas:</strong> los activos cotizan en '
            + escape(", ".join(sorted({a["currency"] for a in report["assets"] if a.get("currency")})))
            + ". Cada línea refleja el cambio de precio en su propia moneda, sin conversión cambiaria, "
            "por lo que la comparación mezcla el movimiento del activo con el del tipo de cambio.</p>"
        )
    elif report.get("unknown_currency"):
        short += (
            '<p class="note">No se pudo confirmar la moneda de cotización de todos los activos. '
            "Si cotizan en monedas distintas, la comparación incluye el efecto del tipo de cambio.</p>"
        )
    rates = report.get("risk_free_rates") or {}
    sharpe_note = (
        "El Sharpe descuenta la tasa libre de riesgo promedio del periodo: "
        + ", ".join(f"{escape(code)} {rate:.2f}% anual ({'CETES' if code == 'MXN' else 'T-bill de EE. UU.'})"
                    for code, rate in sorted(rates.items()))
        + "."
        if rates else "El Sharpe supone una tasa libre de riesgo de 0%."
    )
    if report.get("converted"):
        short += (
            '<p class="note"><strong>Conversión cambiaria:</strong> '
            + escape(" ".join(note["message"] for note in report["converted"]))
            + "</p>"
        )
    if show_returns or show_risk:
        table_section = f"""<section aria-labelledby="table-heading">
<h2 id="table-heading">Rendimiento y riesgo comparados</h2>
<div class="table-scroll"><table>
<thead><tr>{''.join(header_cells)}</tr></thead>
<tbody>{''.join(comparison_rows)}</tbody>
</table></div>
<p class="note">El rendimiento y el CAGR son variaciones históricas del precio. La volatilidad mide cambios diarios anualizados y la caída máxima refleja la mayor caída desde un máximo previo. {sharpe_note}</p>
{locked_note}
</section>"""
    else:
        table_section = f'<section aria-label="Métricas del plan">{locked_note}</section>'
    basis = ", ".join(
        f'{escape(asset["asset"])}: {"cierre ajustado" if asset["price_basis"] == "adj_close" else "cierre sin ajustar"}'
        for asset in report["assets"]
    )
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Informe comparativo · MarketLens</title>
<style>
  *{{box-sizing:border-box}}
  body{{margin:0;background:#060606;color:#f4f4f4;font:15px/1.6 Inter,system-ui,-apple-system,"Segoe UI",sans-serif}}
  .toolbar{{position:sticky;top:0;background:#0c0c0c;color:#fff;border-bottom:1px solid #333;padding:14px 30px;display:flex;align-items:center;justify-content:space-between;gap:16px;z-index:2}}
  .toolbar span{{font-weight:700;letter-spacing:.07em}}
  button{{font:inherit;background:#fff;color:#090909;border:0;padding:9px 18px;border-radius:9px;font-weight:700;cursor:pointer}}
  .paper{{max-width:980px;margin:24px auto;background:#0e0e0e;border:1px solid #333;padding:45px 55px;box-shadow:0 10px 55px #102b4c12;border-radius:12px}}
  .eyebrow{{text-transform:uppercase;letter-spacing:.16em;font-size:11px;color:#8aafff;font-weight:750}}
  h1{{font-size:34px;line-height:1.2;margin:8px 0 7px;letter-spacing:-1px}}
  h2{{font-size:19px;line-height:1.3;margin:30px 0 12px}}
  .sub{{color:#aaa;margin:4px 0 0}}
  .meta{{display:flex;flex-wrap:wrap;gap:10px;margin-top:20px}}
  .meta span{{background:#1a1a1a;padding:7px 10px;border-radius:7px;font-size:12px}}
  .summary{{background:#181818;border-left:4px solid #8aafff;padding:15px 19px;border-radius:0 10px 10px 0;margin:26px 0}}
  .summary p{{margin:4px 0}}
  .legend{{display:flex;flex-wrap:wrap;gap:18px;font-size:13px;margin:0 0 9px}}
  .legend-item{{display:inline-flex;align-items:center;gap:8px}}
  .legend-item i{{display:inline-block;width:13px;height:13px;border-radius:3px}}
  svg{{width:100%;height:auto;display:block}}
  table{{border-collapse:collapse;width:100%;font-size:13px}}
  th,td{{padding:12px 10px;border-bottom:1px solid #383838;text-align:right}}
  th:first-child{{text-align:left}}
  thead{{background:#1e1e1e}}
  .note{{color:#bbb;font-size:12px;margin:9px 0 0}}
  .warning{{color:#ffe1ac;background:#38291b;padding:12px 15px;border-radius:8px}}
  .fine-print{{font-size:12px;color:#5d6b7d}}
  .footer{{border-top:1px solid #e0e5ec;padding-top:16px;margin-top:35px;font-size:11px;color:#5d6b7d}}
  @media(max-width:700px){{.paper{{padding:22px 16px;margin:0;border-radius:0}}.toolbar{{padding:12px 16px}}h1{{font-size:28px}}.table-scroll{{overflow:auto}}table{{min-width:630px}}}}
  @media print{{@page{{size:A4;margin:13mm}}body{{background:#fff;color:#111;font-size:12px;-webkit-print-color-adjust:exact;print-color-adjust:exact}}.toolbar{{display:none}}.paper{{padding:0;margin:0;box-shadow:none;max-width:none;background:#fff;border:0}}.meta span{{background:#eee}}.summary{{background:#f2f5fa;color:#111}}thead{{background:#eee}}.note,.sub,.fine-print,.footer{{color:#444}}th,td{{border-color:#ccc}}.warning{{background:#fff6e9;color:#70420a}}h1{{font-size:29px}}h2{{break-after:avoid}}.summary,svg,table{{break-inside:avoid}}}}
</style>
</head>
<body>
<div class="toolbar"><span>MARKETLENS · INFORMES</span><button type="button" onclick="window.print()">Imprimir / Guardar PDF</button></div>
<main class="paper">
<div class="eyebrow">Investigación de mercado · informe histórico</div>
<h1>Comparación de activos</h1>
<p class="sub">Reporte generado con precios históricos observados. No constituye asesoría financiera.</p>
<div class="meta">
<span><strong>Periodo solicitado:</strong> {escape(report["requested_start"])} a {escape(report["requested_end"])}</span>
<span><strong>Periodo comparable:</strong> {escape(report["actual_start"])} a {escape(report["actual_end"])}</span>
<span><strong>Sesiones coincidentes:</strong> {observations}</span>
<span><strong>Generado:</strong> {escape(report["generated_at"])}</span>
</div>
<section class="summary" aria-labelledby="summary-heading">
<h2 id="summary-heading" style="margin:0 0 8px">Resumen en palabras sencillas</h2>
<p>En las <strong>{observations} sesiones compartidas</strong> del periodo observado,
{best_sentence}</p>
{risks}
</section>
{short}
<section aria-labelledby="chart-heading">
<h2 id="chart-heading">Cómo evolucionó el valor (base 100)</h2>
<div class="legend">{''.join(legend)}</div>
{_chart_svg(report)}
<p class="note">Cada línea comienza en 100 en la primera sesión compartida. Una lectura de 110 significa un aumento histórico de 10% desde esa fecha, no un precio en pesos.</p>
</section>
{table_section}
<section aria-labelledby="method-heading">
<h2 id="method-heading">Metodología y limitaciones</h2>
<p class="fine-print">
Fuente: Yahoo Finance mediante yfinance. Los instrumentos se comparan exclusivamente en fechas de cotización coincidentes, excluyendo días sin precios válidos. Los retornos diarios y la volatilidad se calculan sobre esas sesiones, con 252 sesiones por año. El CAGR utiliza días calendario transcurridos y no constituye una predicción. Para cada activo se usaron: {basis}.
</p>
<p class="fine-print">
No se incluyen impuestos, comisiones, costos de compraventa, inflación ni efectos cambiarios. Los resultados pueden cambiar por ajustes de datos, dividendos, disponibilidad del proveedor y sesgos de selección. La comparación de precios no representa el desempeño de una cartera concreta. Ningún resultado garantiza desempeño futuro ni es una señal de compra/venta.
</p>
</section>
<div class="footer">MarketLens · Informe experimental para evaluación del producto. Verifica la información con fuentes oficiales antes de utilizarla profesionalmente.</div>
</main>
</body>
</html>"""


def render_report_error(message: str) -> str:
    text = escape(message)
    return (
        '<!doctype html><html lang="es"><meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>MarketLens · Informe no disponible</title>'
        '<body style="background:#0b0b0b;color:white;font:16px system-ui;padding:40px">'
        f'<h1>No se pudo generar el informe</h1><p>{text}</p>'
        '<p>Regresa a MarketLens, ajusta tus activos o las fechas e inténtalo de nuevo.</p>'
        '</body></html>'
    )
