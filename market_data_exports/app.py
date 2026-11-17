"""Local MarketLens web app for querying and exporting historical market data."""

from __future__ import annotations


from datetime import date, datetime, timedelta
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import secrets
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

from analytics import comprehensive_risk_metrics, detect_chart_patterns, historical_scenarios
from billing import (
    BillingError,
    BillingNotConfigured,
    DownloadLimitReached,
    PLANS,
    account_status,
    check_download_available,
    create_preapproval,
    handle_webhook,
    local_subscription_status,
    record_download,
    verify_webhook_signature,
)
from market_data_download import ASSET_TICKERS, download_market_data
from market_catalog import MAX_SELECTED_ASSETS, search_assets, market_trending, featured_assets, valid_symbol
from reports import build_comparison_report, render_report_error, render_report_html

HOST = os.environ.get("MARKETLENS_BIND_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
PAGE_PATH = Path(__file__).with_name("index.html")
LOGO_PATH = Path(__file__).with_name("marketlens-orbital-logo.png")
HERO_GIF_PATH = Path(__file__).with_name("marketlens-hero-orbit-rotate.gif")
USER_COOKIE = "marketlens_visitor"
DEMO_MODE = os.environ.get("MARKETLENS_DEMO", "false").strip().lower() in {"1", "true", "yes", "on"}


def calculate_returns(data: pd.DataFrame) -> list[dict]:
    """Calculate cumulative and annualized adjusted-price returns per asset."""
    results = []
    for asset, asset_data in data.groupby("asset"):
        price_column = "adj_close" if "adj_close" in asset_data.columns else "close"
        points = asset_data[["date", price_column]].copy()
        points[price_column] = pd.to_numeric(points[price_column], errors="coerce")
        points = points.dropna().sort_values("date")
        if len(points) < 2:
            continue
        first_date = date.fromisoformat(str(points.iloc[0]["date"])[:10])
        last_date = date.fromisoformat(str(points.iloc[-1]["date"])[:10])
        first_price = float(points.iloc[0][price_column])
        last_price = float(points.iloc[-1][price_column])
        elapsed_days = (last_date - first_date).days
        if first_price <= 0 or elapsed_days <= 0:
            continue
        cumulative = (last_price / first_price - 1) * 100
        annualized = ((last_price / first_price) ** (365.25 / elapsed_days) - 1) * 100
        results.append(
            {
                "asset": asset,
                "start_date": first_date.isoformat(),
                "end_date": last_date.isoformat(),
                "start_price": first_price,
                "end_price": last_price,
                "cumulative_return_pct": cumulative,
                "annualized_return_pct": annualized,
                "price_basis": "adj_close" if price_column == "adj_close" else "close",
            }
        )
    return results


def report_access(account: dict) -> dict:
    """Which comparison-report sections a plan may see (same gates as /api/data).

    Free: base-100 chart only. Basic: + cumulative return and CAGR.
    Intermediate/Advanced (or demo preview): + volatility, drawdown and Sharpe.
    """
    if DEMO_MODE:
        return {"returns": True, "risk": True}
    return {
        "returns": bool(account.get("metrics_enabled")),
        "risk": bool(account.get("analytics_enabled")),
    }


def parse_query(query: str) -> tuple[list[str], str, str]:
    """Validate requested assets and inclusive ISO date range."""
    params = parse_qs(query)
    assets = params.get("assets", [""])[0].split(",")
    assets = [asset.strip() for asset in assets if asset.strip()]
    if not assets:
        raise ValueError("Selecciona al menos un activo.")

    if len(assets) > MAX_SELECTED_ASSETS or len(set(assets)) != len(assets):
        raise ValueError("Selecciona hasta cinco activos diferentes.")
    unknown_assets = {asset for asset in assets
                      if asset not in ASSET_TICKERS and not valid_symbol(asset)}
    if unknown_assets:
        raise ValueError("La selección incluye un símbolo no válido.")

    try:
        start = date.fromisoformat(params.get("start", [""])[0])
        end = date.fromisoformat(params.get("end", [""])[0])
    except ValueError as exc:
        raise ValueError("Selecciona fechas válidas.") from exc

    if start > end:
        raise ValueError("La fecha inicial no puede ser posterior a la fecha final.")
    if end > date.today():
        raise ValueError("La fecha final no puede estar en el futuro.")

    # yfinance treats its end date as exclusive; add one day to include the UI date.
    return assets, start.isoformat(), (end + timedelta(days=1)).isoformat()


class MarketLensHandler(BaseHTTPRequestHandler):
    server_version = "MarketLens/0.1"

    def do_GET(self) -> None:
        request = urlparse(self.path)
        if request.path in {"/", "/index.html"}:
            self._send_file()
        elif request.path == "/marketlens-orbital-logo.png":
            self._send_logo()
        elif request.path == "/marketlens-hero-orbit-rotate.gif":
            self._send_hero_gif()
        elif request.path == "/billing/return":
            self._billing_return(request.query)
        elif request.path == "/api/assets":
            self._send_json({"assets": list(ASSET_TICKERS)})
        elif request.path == "/api/search":
            self._search_assets(request.query)
        elif request.path == "/api/movers":
            self._top_movers(request.query)
        elif request.path == "/api/featured":
            self._featured(request.query)
        elif request.path == "/api/account":
            self._send_json(self._account_payload())
        elif request.path == "/informe":
            self._show_comparison_report(request.query)
        elif request.path in {"/api/data", "/api/export"}:
            self._query_data(request.query, request.path == "/api/export")
        else:
            self.send_error(404, "No se encontró esta página.")

    def do_POST(self) -> None:
        request = urlparse(self.path)
        if request.path == "/api/billing/checkout":
            self._create_checkout()
        elif request.path == "/api/billing/webhook":
            self._mercado_pago_webhook(request.query)
        else:
            self.send_error(404, "No se encontró esta página.")

    def _user_id(self) -> str:
        cached = getattr(self, "marketlens_user_id", None)
        if cached:
            return cached
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        value = cookies.get(USER_COOKIE)
        if value and re.fullmatch(r"[A-Za-z0-9_-]{32,64}", value.value):
            self.marketlens_user_id = value.value
        else:
            self.marketlens_user_id = secrets.token_urlsafe(32)
        return self.marketlens_user_id

    def _set_user_cookie(self, user_id: str) -> None:
        secure = "; Secure" if os.environ.get("MARKETLENS_PUBLIC_URL", "").startswith("https://") else ""
        self.send_header(
            "Set-Cookie",
            f"{USER_COOKIE}={user_id}; Path=/; HttpOnly; SameSite=Lax; Max-Age=31536000{secure}",
        )

    def _same_origin_request(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return False
        parsed = urlparse(origin)
        return parsed.netloc.lower() == self.headers.get("Host", "").lower()

    def _account_payload(self) -> dict:
        user_id = self._user_id()
        payload = account_status(user_id)
        payload["demo_mode"] = DEMO_MODE
        payload["plans"] = {
            plan_id: {key: plan[key] for key in ("name", "price_mxn", "downloads")}
            for plan_id, plan in PLANS.items()
        }
        return payload

    def _send_file(self) -> None:
        try:
            content = PAGE_PATH.read_bytes()
        except OSError:
            self.send_error(500, "No se pudo cargar la interfaz.")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        user_id = self._user_id()
        self._set_user_cookie(user_id)
        self.end_headers()
        self.wfile.write(content)

    def _send_logo(self) -> None:
        try:
            content = LOGO_PATH.read_bytes()
        except OSError:
            self.send_error(404, "No se encontró el logo de MarketLens.")
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(content)

    def _send_hero_gif(self) -> None:
        """Serve the lightweight, prerendered MarketLens hero animation."""
        try:
            content = HERO_GIF_PATH.read_bytes()
        except OSError:
            self.send_error(404, "No se encontró la animación de MarketLens.")
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/gif")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "public, max-age=300")
        self.end_headers()
        self.wfile.write(content)

    def _send_json(self, payload: dict, status: int = 200, set_cookie: bool = True) -> None:
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        if set_cookie:
            self._set_user_cookie(self._user_id())
        self.end_headers()
        self.wfile.write(content)

    def _search_assets(self, query: str) -> None:
        params = parse_qs(query)
        term = params.get("q", [""])[0]
        try:
            matches = search_assets(term)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        except Exception:
            self._send_json(
                {"error": "No pudimos buscar activos en este momento. Intenta de nuevo."}, 502
            )
            return
        self._send_json({"results": matches}, set_cookie=False)

    def _featured(self, query: str) -> None:
        category = parse_qs(query).get("category", ["all"])[0]
        try:
            data = featured_assets(category)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400, set_cookie=False)
            return
        self._send_json(data, set_cookie=False)

    def _top_movers(self, query: str) -> None:
        params = parse_qs(query)
        category = params.get("category", ["active"])[0]
        try:
            result = market_trending(category)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        except Exception:
            self._send_json(
                {"error": "El ranking no está disponible ahora. No mostraremos cifras inventadas."},
                502,
            )
            return
        self._send_json(result, set_cookie=False)

    def _query_data(self, query: str, export: bool) -> None:
        try:
            assets, start, exclusive_end = parse_query(query)
            if export and not DEMO_MODE:
                check_download_available(self._user_id())
            data = download_market_data(assets, start, exclusive_end)
        except DownloadLimitReached as exc:
            self._send_json(
                {
                    "error": "Alcanzaste tu límite mensual de descargas. Elige un plan para continuar.",
                    "account": exc.account,
                },
                429,
            )
            return
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        except Exception:
            print("Market-data request failed; check the provider connection and ticker availability.")
            self._send_json(
                {"error": "No se pudo consultar el proveedor. Revisa tu conexión e inténtalo de nuevo."},
                502,
            )
            return

        if export:
            content = data.to_csv(index=False).encode("utf-8-sig")
            try:
                usage = (
                    account_status(self._user_id())
                    if DEMO_MODE
                    else record_download(self._user_id())
                )
            except DownloadLimitReached as exc:
                self._send_json(
                    {
                        "error": "Alcanzaste tu límite mensual de descargas. Elige un plan para continuar.",
                        "account": exc.account,
                    },
                    429,
                )
                return
            filename = f"marketlens_{date.today().isoformat()}.csv"
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header(
                "Content-Disposition", f'attachment; filename="{filename}"'
            )
            self.send_header("X-MarketLens-Downloads-Used", str(usage["downloads_used"]))
            self.send_header("Content-Length", str(len(content)))
            self._set_user_cookie(self._user_id())
            self.end_headers()
            self.wfile.write(content)
            return

        clean_data = data.astype(object).where(pd.notna(data), None)
        account = account_status(self._user_id())
        account["demo_mode"] = DEMO_MODE
        result = {
            "rows": clean_data.to_dict(orient="records"),
            "count": len(data),
            "assets": sorted(data["asset"].unique().tolist()),
            "updated_at": datetime.now().astimezone().isoformat(timespec="minutes"),
            "source": "Yahoo Finance · yfinance",
            "account": account,
            "demo_mode": DEMO_MODE,
        }
        if DEMO_MODE or account["analytics_enabled"]:
            metrics_data = data
            if "S&P 500" not in data["asset"].unique():
                try:
                    benchmark_data = download_market_data(["S&P 500"], start, exclusive_end)
                    metrics_data = pd.concat([data, benchmark_data], ignore_index=True)
                except Exception:
                    print("Benchmark data unavailable; relative-risk metrics will be omitted.")
            result["risk_metrics"] = [
                metric for metric in comprehensive_risk_metrics(metrics_data)
                if metric["asset"] in set(assets)
            ]
            result["returns"] = calculate_returns(data)
            result["patterns"] = [
                {"asset": asset, **pattern}
                for asset, asset_data in data.groupby("asset")
                for pattern in detect_chart_patterns(asset_data)
            ]
            result["scenarios"] = historical_scenarios(data)
        elif account["metrics_enabled"]:
            result["returns"] = calculate_returns(data)
        self._send_json(result)

    def _send_report_html(self, body: str, status: int = 200) -> None:
        content = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def _show_comparison_report(self, query: str) -> None:
        """Generate an on-demand printable historical comparison (local MVP)."""
        try:
            assets, start, exclusive_end = parse_query(query)
            if not 2 <= len(set(assets)) <= 3 or len(assets) != len(set(assets)):
                raise ValueError("Selecciona 2 o 3 activos diferentes para comparar.")
        except ValueError as exc:
            self._send_report_html(render_report_error(str(exc)), 400)
            return

        try:
            data = download_market_data(assets, start, exclusive_end)
            actual_end = (date.fromisoformat(exclusive_end) - timedelta(days=1)).isoformat()
            report = build_comparison_report(data, assets, start, actual_end)
        except ValueError as exc:
            self._send_report_html(render_report_error(str(exc)), 422)
            return
        except Exception:
            print("MarketLens report request failed; inspect data-provider availability.")
            self._send_report_html(
                render_report_error("El proveedor de datos no respondió correctamente. Inténtalo de nuevo."),
                502,
            )
            return

        account = account_status(self._user_id())
        self._send_report_html(render_report_html(report, report_access(account)))

    def _request_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 10_000:
            raise ValueError("La solicitud está vacía o es demasiado grande.")
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Formato de solicitud no válido.")
        return payload

    def _create_checkout(self) -> None:
        if not self._same_origin_request():
            self._send_json({"error": "Origen de solicitud no permitido."}, 403)
            return
        try:
            payload = self._request_json()
            result = create_preapproval(
                self._user_id(),
                str(payload.get("plan_id", "")),
                str(payload.get("email", "")).strip(),
            )
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        except BillingNotConfigured as exc:
            self._send_json({"error": str(exc), "code": "billing_not_configured"}, 503)
            return
        except BillingError as exc:
            self._send_json({"error": str(exc)}, 502)
            return
        self._send_json(result)

    def _billing_return(self, query: str) -> None:
        """Report the status the webhook already recorded; never change it here.

        The return URL is controlled by the browser, so it is not trusted to
        activate a plan. Only signed webhooks update subscription status.
        """
        params = parse_qs(query)
        provider_id = params.get("preapproval_id", params.get("id", [""]))[0]
        message = "pending"
        if provider_id:
            message = local_subscription_status(provider_id, self._user_id())
        self.send_response(303)
        self.send_header("Location", f"/?subscription={message}#plans")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _mercado_pago_webhook(self, query: str) -> None:
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(min(length, 10_000)) if length > 0 else b""
        if not verify_webhook_signature(self.headers, query):
            self._send_json({"error": "Firma de notificación no válida."}, 401, set_cookie=False)
            return
        try:
            outcome = handle_webhook(query, body)
        except BillingError:
            # Transient provider problem: a non-2xx makes Mercado Pago retry later.
            self._send_json({"error": "No se pudo actualizar la suscripción."}, 502, set_cookie=False)
            return
        self._send_json({"received": True, "subscription_status": outcome}, set_cookie=False)

    def log_message(self, format: str, *args: object) -> None:
        print(f"[{self.log_date_time_string()}] {format % args}")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), MarketLensHandler)
    print(f"MarketLens está disponible en http://{HOST}:{PORT}")
    print("Presiona Ctrl+C para detener la aplicación.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrando MarketLens...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
