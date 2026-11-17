"""Subscription quotas and optional Mercado Pago preapproval integration."""

from __future__ import annotations

from datetime import datetime, timezone
from contextlib import contextmanager
from collections.abc import Generator
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DB_PATH = Path(os.environ.get("MARKETLENS_DB_PATH", Path(__file__).with_name("marketlens.sqlite3")))
FREE_PLAN = {"name": "Gratis", "price_mxn": 0, "downloads": 5, "analytics": False}
PLANS: dict[str, dict[str, Any]] = {
    "basic": {"name": "Básico", "price_mxn": 249, "downloads": 20, "analytics": False},
    "intermediate": {"name": "Intermedio", "price_mxn": 499, "downloads": 100, "analytics": True},
    "advanced": {"name": "Avanzado", "price_mxn": 999, "downloads": None, "analytics": True},
}
MERCADO_PAGO_API = "https://api.mercadopago.com"


@contextmanager
def _connect(db_path: Path | str | None = None) -> Generator[sqlite3.Connection, None, None]:
    path = Path(db_path) if db_path is not None else DB_PATH
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database(db_path: Path | str | None = None) -> None:
    with _connect(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS monthly_downloads (
                user_id TEXT NOT NULL,
                month TEXT NOT NULL,
                downloads INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, month)
            );
            CREATE TABLE IF NOT EXISTS subscriptions (
                user_id TEXT NOT NULL,
                provider_id TEXT NOT NULL UNIQUE,
                plan_id TEXT NOT NULL,
                status TEXT NOT NULL,
                payer_email TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, provider_id)
            );
            """
        )


def current_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def account_status(user_id: str, db_path: Path | str | None = None) -> dict[str, Any]:
    initialize_database(db_path)
    month = current_month()
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT plan_id, status FROM subscriptions WHERE user_id = ? "
            "ORDER BY updated_at DESC LIMIT 1",
            (user_id,),
        ).fetchone()
        usage = connection.execute(
            "SELECT downloads FROM monthly_downloads WHERE user_id = ? AND month = ?",
            (user_id, month),
        ).fetchone()
    plan_id = (
        row["plan_id"]
        if row and row["status"] == "authorized" and row["plan_id"] in PLANS
        else "free"
    )
    plan = FREE_PLAN if plan_id == "free" else PLANS[plan_id]
    used = usage["downloads"] if usage else 0
    return {
        "plan_id": plan_id,
        "plan_name": plan["name"],
        "downloads_used": used,
        "downloads_limit": plan["downloads"],
        "downloads_remaining": None if plan["downloads"] is None else max(plan["downloads"] - used, 0),
        "period": month,
        "metrics_enabled": plan_id != "free",
        "analytics_enabled": bool(plan["analytics"]),
        "mercado_pago_configured": bool(os.environ.get("MP_ACCESS_TOKEN") and os.environ.get("MARKETLENS_PUBLIC_URL")),
    }


def record_download(user_id: str, db_path: Path | str | None = None) -> dict[str, Any]:
    """Atomically count one successful file export or raise when over quota."""
    initialize_database(db_path)
    month = current_month()
    with _connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT plan_id, status FROM subscriptions WHERE user_id = ? "
            "ORDER BY updated_at DESC LIMIT 1",
            (user_id,),
        ).fetchone()
        plan_id = (
            row["plan_id"]
            if row and row["status"] == "authorized" and row["plan_id"] in PLANS
            else "free"
        )
        limit = FREE_PLAN["downloads"] if plan_id == "free" else PLANS[plan_id]["downloads"]
        usage = connection.execute(
            "SELECT downloads FROM monthly_downloads WHERE user_id = ? AND month = ?",
            (user_id, month),
        ).fetchone()
        used = usage["downloads"] if usage else 0
        if limit is not None and used >= limit:
            connection.rollback()
            raise DownloadLimitReached(account_status(user_id, db_path))
        connection.execute(
            "INSERT INTO monthly_downloads (user_id, month, downloads) VALUES (?, ?, 1) "
            "ON CONFLICT(user_id, month) DO UPDATE SET downloads = downloads + 1",
            (user_id, month),
        )
        connection.commit()
    return account_status(user_id, db_path)


def check_download_available(user_id: str) -> dict[str, Any]:
    """Fast-fail at an exhausted quota before making an external data request."""
    account = account_status(user_id)
    remaining = account["downloads_remaining"]
    if remaining is not None and remaining <= 0:
        raise DownloadLimitReached(account)
    return account


class DownloadLimitReached(Exception):
    def __init__(self, account: dict[str, Any]) -> None:
        super().__init__("Se alcanzó el límite mensual de exportaciones.")
        self.account = account


def create_preapproval(user_id: str, plan_id: str, email: str) -> dict[str, str]:
    if plan_id not in PLANS:
        raise ValueError("El plan seleccionado no existe.")
    if not email or len(email) > 254 or "@" not in email:
        raise ValueError("Escribe un correo electrónico válido para Mercado Pago.")

    initialize_database()
    with _connect() as connection:
        existing = connection.execute(
            "SELECT status FROM subscriptions WHERE user_id = ? "
            "ORDER BY updated_at DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    if existing and existing["status"] in {"authorized", "pending"}:
        raise ValueError(
            "Ya existe una suscripción activa o pendiente para esta cuenta. "
            "Cancélala en Mercado Pago antes de iniciar otro plan."
        )

    access_token = os.environ.get("MP_ACCESS_TOKEN")
    public_url = os.environ.get("MARKETLENS_PUBLIC_URL", "").rstrip("/")
    if not access_token or not public_url.startswith("https://"):
        raise BillingNotConfigured(
            "Mercado Pago requiere MP_ACCESS_TOKEN y MARKETLENS_PUBLIC_URL público con HTTPS."
        )

    plan = PLANS[plan_id]
    payload = {
        "reason": f"MarketLens {plan['name']} — suscripción mensual",
        "auto_recurring": {
            "frequency": 1,
            "frequency_type": "months",
            "transaction_amount": plan["price_mxn"],
            "currency_id": "MXN",
        },
        "back_url": f"{public_url}/billing/return",
        "payer_email": email,
        "external_reference": f"marketlens:{user_id}:{plan_id}",
        "status": "pending",
    }
    response = _mp_request("POST", "/preapproval", access_token, payload)
    provider_id = response.get("id")
    checkout_url = response.get("sandbox_init_point") or response.get("init_point")
    if not provider_id or not checkout_url:
        raise BillingError("Mercado Pago no devolvió un enlace de autorización válido.")

    with _connect() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO subscriptions "
            "(user_id, provider_id, plan_id, status, payer_email, updated_at) "
            "VALUES (?, ?, ?, 'pending', ?, ?)",
            (user_id, str(provider_id), plan_id, email, datetime.now(timezone.utc).isoformat()),
        )
    return {"checkout_url": checkout_url}


def refresh_preapproval(provider_id: str, user_id: str | None = None) -> str:
    access_token = os.environ.get("MP_ACCESS_TOKEN")
    if not access_token:
        raise BillingNotConfigured("Mercado Pago aún no está configurado.")
    initialize_database()
    with _connect() as connection:
        row = connection.execute(
            "SELECT user_id, plan_id FROM subscriptions WHERE provider_id = ?",
            (provider_id,),
        ).fetchone()
    if row is None or (user_id is not None and row["user_id"] != user_id):
        raise ValueError("No se encontró una autorización pendiente para esta cuenta.")

    remote = _mp_request("GET", f"/preapproval/{provider_id}", access_token)
    expected_reference = f"marketlens:{row['user_id']}:{row['plan_id']}"
    status = str(remote.get("status", "unknown"))
    if remote.get("external_reference") != expected_reference:
        raise BillingError("No se pudo validar la referencia de la suscripción.")
    with _connect() as connection:
        connection.execute(
            "UPDATE subscriptions SET status = ?, updated_at = ? WHERE provider_id = ?",
            (status, datetime.now(timezone.utc).isoformat(), provider_id),
        )
    return status


def verify_webhook_signature(headers: Any, query: str, secret: str | None = None) -> bool:
    """Validate Mercado Pago's x-signature manifest for a webhook notification."""
    secret = secret or os.environ.get("MP_WEBHOOK_SECRET", "")
    signature_header = headers.get("x-signature", "")
    request_id = headers.get("x-request-id", "")
    if not secret or not signature_header or not request_id:
        return False
    values = dict(
        item.strip().split("=", 1)
        for item in signature_header.split(",")
        if "=" in item
    )
    timestamp = values.get("ts", "")
    received = values.get("v1", "")
    if not timestamp.isdigit() or not received:
        return False
    if abs(int(time.time()) - int(timestamp)) > 300:
        return False
    data_id = parse_data_id(query)
    manifest = f"id:{data_id};request-id:{request_id};ts:{timestamp};"
    expected = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received)


def parse_data_id(query: str) -> str:
    from urllib.parse import parse_qs

    params = parse_qs(query)
    data_id = params.get("data.id", params.get("id", [""]))[0]
    return data_id.strip().lower()


def _mp_request(method: str, path: str, access_token: str, payload: dict | None = None) -> dict:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        f"{MERCADO_PAGO_API}{path}",
        data=body,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "X-Idempotency-Key": hashlib.sha256(f"{path}:{time.time_ns()}".encode()).hexdigest(),
        },
        method=method,
    )
    try:
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Mercado Pago request failed: {type(exc).__name__}")
        raise BillingError("No se pudo completar la operación con Mercado Pago. Inténtalo más tarde.") from exc
    if not isinstance(result, dict):
        raise BillingError("Mercado Pago devolvió una respuesta inesperada.")
    return result


class BillingError(Exception):
    """Safe billing integration failure for HTTP responses."""


class BillingNotConfigured(BillingError):
    """The environment does not contain production checkout configuration."""
