"""Local MarketLens web app for querying and exporting historical market data."""

from __future__ import annotations


from datetime import date, datetime, timedelta
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import os
import re
import secrets
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import pandas as pd

from accounts import (
    TERMS_VERSION,
    AuthError,
    TooManyAttempts,
    authenticate,
    change_password,
    create_account,
    create_session,
    delete_account,
    delete_comparison,
    end_session,
    is_account_billing_id,
    list_comparisons,
    save_comparison,
    session_user,
)
from analytics import comprehensive_risk_metrics, correlation_matrix, detect_chart_patterns, historical_scenarios
from billing import (
    BillingError,
    BillingNotConfigured,
    DownloadLimitReached,
    PLANS,
    account_status,
    activate_simulated_plan,
    cancel_simulated_plan,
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
from fx import convert_currency, parse_currency
import reference_data
import snapshots

HOST = os.environ.get("MARKETLENS_BIND_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
PAGE_PATH = Path(__file__).with_name("index.html")
LEGAL_PAGES = {
    "/privacidad": Path(__file__).with_name("legal") / "privacidad.html",
    "/terminos": Path(__file__).with_name("legal") / "terminos.html",
}
LOGO_PATH = Path(__file__).with_name("marketlens-orbital-logo.png")
HERO_GIF_PATH = Path(__file__).with_name("marketlens-hero-orbit-rotate.gif")
USER_COOKIE = "marketlens_visitor"
SESSION_COOKIE = "marketlens_session"
SESSION_MAX_AGE = 30 * 24 * 3600
DEMO_MODE = os.environ.get("MARKETLENS_DEMO", "false").strip().lower() in {"1", "true", "yes", "on"}
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
BETA_COOKIE = "marketlens_beta"
# Reachable without the invite only when Mercado Pago is configured (it must call the webhook).
BETA_WEBHOOK_PATH = "/api/billing/webhook"


def beta_token() -> str:
    """Private-beta invite code. When set, the app is invisible without it (link or cookie)."""
    return os.environ.get("MARKETLENS_BETA_TOKEN", "").strip()


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def checkout_mode() -> str:
    """How the plan buttons behave.

    "mercado_pago": real recurring checkout (credentials + public HTTPS URL set).
    "simulated":    test checkout that changes the plan without charging. Only when
                    Mercado Pago is NOT configured and the server is bound to this
                    computer (or MARKETLENS_SIMULATED_CHECKOUT=true is set explicitly).
    "unavailable":  neither; the buttons explain that payments are not configured.
    """
    if os.environ.get("MP_ACCESS_TOKEN") and os.environ.get("MARKETLENS_PUBLIC_URL", "").startswith("https://"):
        return "mercado_pago"
    if HOST in LOOPBACK_HOSTS or _env_flag("MARKETLENS_SIMULATED_CHECKOUT"):
        return "simulated"
    return "unavailable"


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


def risk_free_rates_for(currencies, start: str, end: str) -> list[dict]:
    """Average risk-free rate over the period for each quote currency (CETES for MXN,
    3-month T-bill for USD). Currencies without a source are left out (0% is used)."""
    found = []
    for currency in sorted({code for code in currencies if code}):
        info = reference_data.risk_free(currency, start, end)
        if info:
            found.append(info)
    return found


def add_inflation(returns: list[dict], currency_by_asset: dict[str, str]) -> list[dict]:
    """Add the period's consumer-price inflation and the inflation-adjusted (real) return."""
    for item in returns:
        info = reference_data.inflation(currency_by_asset.get(item["asset"]), item["start_date"], item["end_date"])
        item["inflation"] = info
        item["real_return_pct"] = reference_data.real_return_pct(
            item.get("cumulative_return_pct"), info["inflation_pct"] if info else None)
    return returns


def currency_map(data: pd.DataFrame) -> dict[str, str]:
    if "currency" not in data.columns:
        return {}
    known = data.dropna(subset=["currency"]).groupby("asset")["currency"].first()
    return {asset: str(code).upper() for asset, code in known.items()}


def source_label(saved_assets: list[str]) -> str:
    if not saved_assets:
        return "Yahoo Finance · datos históricos"
    when = snapshots.saved_on() or "fecha desconocida"
    return f"Copia guardada de Yahoo Finance ({when}) · sin conexión al proveedor"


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

    def _beta_allowed(self, request) -> bool:
        """Private-beta gate. Returns True when the request may proceed. Without the
        invite link (or its cookie) the server sends nothing at all and closes the
        connection, so to an outsider the address looks dead, not protected."""
        token = beta_token()
        if not token:
            return True
        if request.path == BETA_WEBHOOK_PATH and checkout_mode() == "mercado_pago":
            return True
        cookie = self._cookie(BETA_COOKIE) or ""
        if cookie and hmac.compare_digest(cookie.encode(), token.encode()):
            return True
        params = parse_qs(request.query)
        invite = params.pop("invite", [""])[0]
        if self.command == "GET" and invite and hmac.compare_digest(invite.encode(), token.encode()):
            # Remember the invite, then drop it from the address bar.
            remaining = urlencode({key: values[0] for key, values in params.items()})
            self.send_response(303)
            self.send_header("Set-Cookie", f"{BETA_COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=2592000{self._secure_flag()}")
            self.send_header("Location", request.path + (f"?{remaining}" if remaining else ""))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return False
        self.close_connection = True   # no status, no headers, no body
        return False

    def _other_method(self) -> None:
        """HEAD/PUT/DELETE/...: invisible behind the beta gate, otherwise 405."""
        if self._beta_allowed(urlparse(self.path)):
            self.send_error(405, "Método no permitido.")

    do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _other_method

    def do_GET(self) -> None:
        request = urlparse(self.path)
        if not self._beta_allowed(request):
            return
        if request.path in {"/", "/index.html"}:
            self._send_file()
        elif request.path in LEGAL_PAGES:
            self._send_legal(LEGAL_PAGES[request.path])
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
        elif request.path == "/api/saved":
            self._saved_list()
        elif request.path == "/informe":
            self._show_comparison_report(request.query)
        elif request.path in {"/api/data", "/api/export"}:
            self._query_data(request.query, request.path == "/api/export")
        else:
            self.send_error(404, "No se encontró esta página.")

    def do_POST(self) -> None:
        request = urlparse(self.path)
        if not self._beta_allowed(request):
            return
        if request.path == "/api/billing/checkout":
            self._create_checkout()
        elif request.path in {"/api/auth/signup", "/api/auth/login", "/api/auth/logout"}:
            self._auth(request.path.rsplit("/", 1)[-1])
        elif request.path == "/api/saved":
            self._saved_create()
        elif request.path == "/api/saved/delete":
            self._saved_delete()
        elif request.path == "/api/account/password":
            self._account_password()
        elif request.path == "/api/account/delete":
            self._account_delete()
        elif request.path == "/api/billing/simulate":
            self._simulated_plan(cancel=False)
        elif request.path == "/api/billing/cancel":
            self._simulated_plan(cancel=True)
        elif request.path == "/api/billing/webhook":
            self._mercado_pago_webhook(request.query)
        else:
            self.send_error(404, "No se encontró esta página.")

    def _cookie(self, name: str) -> str | None:
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        value = cookies.get(name)
        return value.value if value else None

    def _account(self) -> dict | None:
        """The signed-in account for this request, or None."""
        if not hasattr(self, "marketlens_account"):
            self.marketlens_account = session_user(self._cookie(SESSION_COOKIE))
        return self.marketlens_account

    def _visitor_id(self) -> str:
        """Anonymous browser id. Never reuses an id that now belongs to an account,
        so signing out cannot leave an account's plan attached to the browser."""
        cached = getattr(self, "marketlens_visitor_id", None)
        if cached:
            return cached
        value = self._cookie(USER_COOKIE)
        if value and re.fullmatch(r"[A-Za-z0-9_-]{32,64}", value) and not is_account_billing_id(value):
            self.marketlens_visitor_id = value
        else:
            self.marketlens_visitor_id = secrets.token_urlsafe(32)
        return self.marketlens_visitor_id

    def _user_id(self) -> str:
        """Key for quotas and subscriptions: the account's billing id when signed in."""
        account = self._account()
        return account["billing_id"] if account else self._visitor_id()

    def _secure_flag(self) -> str:
        public_https = os.environ.get("MARKETLENS_PUBLIC_URL", "").startswith("https://")
        return "; Secure" if public_https or _env_flag("MARKETLENS_SECURE_COOKIES") else ""

    def _client_ip(self) -> str:
        """Caller address for sign-in throttling. Behind a local tunnel (cloudflared)
        every request comes from 127.0.0.1, so the tunnel's client-IP header is used,
        but only when MARKETLENS_TRUST_PROXY is set and the hop itself is local."""
        direct = self.client_address[0]
        if _env_flag("MARKETLENS_TRUST_PROXY") and direct in LOOPBACK_HOSTS:
            forwarded = (self.headers.get("CF-Connecting-IP") or "").strip()
            if forwarded and len(forwarded) <= 64:
                return forwarded
        return direct

    def _set_user_cookie(self, _user_id: str | None = None) -> None:
        self.send_header(
            "Set-Cookie",
            f"{USER_COOKIE}={self._visitor_id()}; Path=/; HttpOnly; SameSite=Lax; Max-Age=31536000{self._secure_flag()}",
        )

    def _same_origin_request(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return False
        parsed = urlparse(origin)
        return parsed.netloc.lower() == self.headers.get("Host", "").lower()

    def _account_view(self) -> dict:
        """Plan/quota status plus who is signed in and how the plan buttons work."""
        payload = account_status(self._user_id())
        account = self._account()
        payload["demo_mode"] = DEMO_MODE
        payload["user"] = {"username": account["username"]} if account else None
        payload["checkout_mode"] = checkout_mode()
        return payload

    def _account_payload(self) -> dict:
        payload = self._account_view()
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

    def _send_legal(self, path: Path) -> None:
        """Privacy notice and terms: static pages, readable without an account."""
        try:
            content = path.read_bytes()
        except OSError:
            self.send_error(500, "No se pudo cargar el documento.")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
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

    def _send_json(self, payload: dict, status: int = 200, set_cookie: bool = True, extra_cookies: list[str] | None = None) -> None:
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        if set_cookie:
            self._set_user_cookie()
        for cookie in extra_cookies or []:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(content)

    def _search_assets(self, query: str) -> None:
        params = parse_qs(query)
        term = params.get("q", [""])[0]
        offline = snapshots.offline_mode()
        try:
            matches = snapshots.search(term) if offline else search_assets(term)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        except Exception:
            # Provider unreachable: search the saved copy instead of failing.
            matches, offline = snapshots.search(term), True
            if not matches:
                self._send_json(
                    {"error": "Sin conexión con el buscador. Sin internet puedes consultar: "
                              + ", ".join(sorted(snapshots.DEMO_TICKERS)[:8]) + "…"}, 502)
                return
        self._send_json({"results": matches, "offline": offline}, set_cookie=False)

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
            target_currency = parse_currency(parse_qs(query).get("currency", [""])[0])
            if export and not DEMO_MODE:
                check_download_available(self._user_id())
            data = download_market_data(assets, start, exclusive_end)
            data, fx_notes = convert_currency(data, target_currency, start, exclusive_end)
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
            content = data.to_csv(index=False, float_format="%.4f").encode("utf-8-sig")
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

        saved_assets = list(data.attrs.get("saved_copy_assets", []))
        currencies = currency_map(data)
        actual_end = (date.fromisoformat(exclusive_end) - timedelta(days=1)).isoformat()
        clean_data = data.astype(object).where(pd.notna(data), None)
        account = self._account_view()
        result = {
            "rows": clean_data.to_dict(orient="records"),
            "count": len(data),
            "assets": sorted(data["asset"].unique().tolist()),
            "updated_at": datetime.now().astimezone().isoformat(timespec="minutes"),
            "source": source_label(saved_assets),
            "saved_copy": {"assets": saved_assets, "saved_on": snapshots.saved_on()} if saved_assets else None,
            "display_currency": target_currency,
            "currencies": currencies,
            "fx_notes": fx_notes,
            "account": account,
            "demo_mode": DEMO_MODE,
        }
        if DEMO_MODE or account["analytics_enabled"]:
            metrics_data = data
            if "S&P 500" not in data["asset"].unique():
                try:
                    benchmark_data = download_market_data(["S&P 500"], start, exclusive_end)
                    benchmark_data, _ = convert_currency(benchmark_data, target_currency, start, exclusive_end)
                    metrics_data = pd.concat([data, benchmark_data], ignore_index=True)
                except Exception:
                    print("Benchmark data unavailable; relative-risk metrics will be omitted.")
            rates = risk_free_rates_for(currency_map(metrics_data).values(), start, actual_end)
            result["risk_free"] = rates
            result["risk_metrics"] = [
                metric for metric in comprehensive_risk_metrics(
                    metrics_data, risk_free_rates={item["currency"]: item["rate_pct"] for item in rates})
                if metric["asset"] in set(assets)
            ]
            result["correlations"] = correlation_matrix(data)
            result["returns"] = add_inflation(calculate_returns(data), currencies)
            result["patterns"] = [
                {"asset": asset, **pattern}
                for asset, asset_data in data.groupby("asset")
                for pattern in detect_chart_patterns(asset_data)
            ]
            result["scenarios"] = historical_scenarios(data)
        elif account["metrics_enabled"]:
            result["returns"] = add_inflation(calculate_returns(data), currencies)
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
            target_currency = parse_currency(parse_qs(query).get("currency", [""])[0])
            if not 2 <= len(set(assets)) <= 3 or len(assets) != len(set(assets)):
                raise ValueError("Selecciona 2 o 3 activos diferentes para comparar.")
        except ValueError as exc:
            self._send_report_html(render_report_error(str(exc)), 400)
            return

        try:
            data = download_market_data(assets, start, exclusive_end)
            data, fx_notes = convert_currency(data, target_currency, start, exclusive_end)
            actual_end = (date.fromisoformat(exclusive_end) - timedelta(days=1)).isoformat()
            rates = risk_free_rates_for(currency_map(data).values(), start, actual_end)
            report = build_comparison_report(
                data, assets, start, actual_end,
                risk_free_rates={item["currency"]: item["rate_pct"] for item in rates}, fx_notes=fx_notes)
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
        if not self._account():
            self._send_json({"error": "Inicia sesión para suscribirte a un plan.", "code": "login_required"}, 401)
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

    def _auth(self, action: str) -> None:
        """Sign up, sign in or sign out. JSON body: {"username", "password"}."""
        if not self._same_origin_request():
            self._send_json({"error": "Origen de solicitud no permitido."}, 403)
            return
        if action == "logout":
            end_session(self._cookie(SESSION_COOKIE))
            # Fresh anonymous id: the signed-out browser starts as a new free visitor.
            self.marketlens_account = None
            self.marketlens_visitor_id = secrets.token_urlsafe(32)
            self._send_json(self._account_view(), extra_cookies=[
                f"{SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0{self._secure_flag()}"])
            return
        try:
            payload = self._request_json()
            username = str(payload.get("username", ""))
            password = str(payload.get("password", ""))
            if action == "signup":
                if payload.get("accept_terms") is not True:
                    raise AuthError("Para crear tu cuenta acepta los Términos y condiciones y el Aviso de privacidad.")
                user = create_account(username, password, visitor_id=self._visitor_id(),
                                      terms_version=TERMS_VERSION)
            else:
                user = authenticate(username, password, client=self._client_ip())
        except TooManyAttempts as exc:
            self._send_json({"error": str(exc)}, 429)
            return
        except AuthError as exc:
            self._send_json({"error": str(exc)}, 400 if action == "signup" else 401)
            return
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        token = create_session(user["id"])
        self.marketlens_account = {"id": user["id"], "username": user["username"], "billing_id": user["billing_id"]}
        self._send_json(self._account_view(), 201 if action == "signup" else 200, extra_cookies=[
            f"{SESSION_COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={SESSION_MAX_AGE}{self._secure_flag()}"])

    def _require_account(self) -> dict | None:
        """Same-origin + signed-in check for account endpoints; answers the request if not."""
        if self.command == "POST" and not self._same_origin_request():
            self._send_json({"error": "Origen de solicitud no permitido."}, 403)
            return None
        account = self._account()
        if not account:
            self._send_json({"error": "Inicia sesión para usar esta función.", "code": "login_required"}, 401)
            return None
        return account

    def _saved_list(self) -> None:
        account = self._require_account()
        if account:
            self._send_json({"comparisons": list_comparisons(account["id"])})

    def _saved_create(self) -> None:
        account = self._require_account()
        if not account:
            return
        try:
            payload = self._request_json()
            raw_assets = payload.get("assets") or []
            if not isinstance(raw_assets, list):
                raise ValueError("Selecciona al menos un activo.")
            assets, start, exclusive_end = parse_query(urlencode({
                "assets": ",".join(str(asset) for asset in raw_assets),
                "start": str(payload.get("start", "")), "end": str(payload.get("end", ""))}))
            currency = parse_currency(str(payload.get("currency", ""))) or ""
            end = (date.fromisoformat(exclusive_end) - timedelta(days=1)).isoformat()
            saved = save_comparison(account["id"], str(payload.get("name", "")), assets, start, end, currency)
        except ValueError as exc:   # AuthError is a ValueError
            self._send_json({"error": str(exc)}, 400)
            return
        self._send_json({"saved": saved, "comparisons": list_comparisons(account["id"])}, 201)

    def _saved_delete(self) -> None:
        account = self._require_account()
        if not account:
            return
        try:
            comparison_id = int(self._request_json().get("id"))
        except (TypeError, ValueError):
            self._send_json({"error": "Comparación no válida."}, 400)
            return
        if not delete_comparison(account["id"], comparison_id):
            self._send_json({"error": "No encontramos esa comparación."}, 404)
            return
        self._send_json({"comparisons": list_comparisons(account["id"])})

    def _account_password(self) -> None:
        account = self._require_account()
        if not account:
            return
        try:
            payload = self._request_json()
            change_password(account["id"], str(payload.get("current_password", "")),
                            str(payload.get("new_password", "")), keep_token=self._cookie(SESSION_COOKIE))
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        self._send_json({"ok": True, "message": "Contraseña actualizada. Cerramos tus otras sesiones."})

    def _account_delete(self) -> None:
        account = self._require_account()
        if not account:
            return
        try:
            delete_account(account["id"], str(self._request_json().get("password", "")))
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        self.marketlens_account = None
        self.marketlens_visitor_id = secrets.token_urlsafe(32)
        self._send_json(self._account_view(), extra_cookies=[
            f"{SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0{self._secure_flag()}"])

    def _simulated_plan(self, cancel: bool) -> None:
        """Test-mode plan change: no payment, only when checkout_mode() is "simulated"."""
        if not self._same_origin_request():
            self._send_json({"error": "Origen de solicitud no permitido."}, 403)
            return
        if not self._account():
            self._send_json({"error": "Inicia sesión para cambiar de plan.", "code": "login_required"}, 401)
            return
        if checkout_mode() != "simulated":
            self._send_json({"error": "El pago simulado no está disponible en este servidor."}, 403)
            return
        try:
            if cancel:
                cancel_simulated_plan(self._user_id())
            else:
                activate_simulated_plan(self._user_id(), str(self._request_json().get("plan_id", "")))
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
            return
        self._send_json(self._account_view())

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


def _prepare_hosted_beta() -> None:
    """Startup checks for a hosted beta (e.g. Render, whose disk resets on restart)."""
    if _env_flag("MARKETLENS_REQUIRE_INVITE") and not beta_token():
        raise SystemExit("MARKETLENS_REQUIRE_INVITE está activo pero falta MARKETLENS_BETA_TOKEN; "
                         "no se inicia para no publicar la app sin invitación.")
    trial_password = os.environ.get("MARKETLENS_TRIAL_PASSWORD", "").strip()
    if trial_password:
        from create_trial_account import create_trial
        username = os.environ.get("MARKETLENS_TRIAL_USERNAME", "prueba.avanzado").strip()
        try:
            result = create_trial(username, trial_password)
        except Exception as exc:  # keep the site up; say why the profile is missing
            print(f"No se pudo crear el perfil de prueba {username}: {exc}", flush=True)
        else:
            print(f"Perfil de prueba listo: {result['username']} ({result['plan']})", flush=True)
    else:
        print("MARKETLENS_TRIAL_PASSWORD no está configurada: no se crea el perfil de prueba.", flush=True)


def main() -> None:
    _prepare_hosted_beta()
    server = ThreadingHTTPServer((HOST, PORT), MarketLensHandler)
    print(f"MarketLens está disponible en http://{HOST}:{PORT}", flush=True)
    print("Presiona Ctrl+C para detener la aplicación.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrando MarketLens...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
