"""Subscription quotas and optional Mercado Pago preapproval integration.

Subscription status changes only when Mercado Pago sends a signed webhook. The
browser's return from checkout never changes a plan; it only reports what the
webhook has already recorded.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from contextlib import contextmanager
from collections.abc import Generator
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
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
# A checkout that has not been confirmed by webhook within this window is treated
# as abandoned, so the visitor can start a new one instead of being blocked forever.
PENDING_CHECKOUT_TTL = timedelta(hours=1)
# Mercado Pago webhook topics that describe a subscription (preapproval) change.
SUBSCRIPTION_WEBHOOK_TYPES = {"subscription_preapproval", "preapproval"}

_initialized_paths: set[str] = set()
_init_lock = threading.Lock()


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
    """Create tables once per database file per process (not on every request)."""
    key = str(Path(db_path) if db_path is not None else DB_PATH)
    with _init_lock:
        if key in _initialized_paths and Path(key).exists():
            return
        _create_tables(db_path)
        _initialized_paths.add(key)


def _create_tables(db_path: Path | str | None = None) -> None:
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
    expire_stale_pending(user_id)
    with _connect() as connection:
        existing = connection.execute(
            "SELECT status FROM subscriptions WHERE user_id = ? "
            "ORDER BY updated_at DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    if existing and existing["status"] == "authorized":
        raise ValueError(
            "Ya existe una suscripción activa para esta cuenta. "
            "Cancélala en Mercado Pago antes de iniciar otro plan."
        )
    if existing and existing["status"] == "pending":
        minutes = int(PENDING_CHECKOUT_TTL.total_seconds() // 60)
        raise ValueError(
            "Tienes un pago en proceso. Si lo abandonaste, podrás iniciar otro "
            f"en un máximo de {minutes} minutos."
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


# ---------- Simulated checkout (local testing only, never charges) ----------
# Used when Mercado Pago is not configured and the server runs on this computer.
# Simulated subscriptions are marked with a "sim_" provider id so they can never
# be confused with, or replace, a real Mercado Pago preapproval.
SIMULATED_PREFIX = "sim_"


def _active_real_subscription(connection, user_id: str) -> bool:
    row = connection.execute(
        "SELECT provider_id, status FROM subscriptions WHERE user_id = ? "
        "ORDER BY updated_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    return bool(row and row["status"] == "authorized" and not row["provider_id"].startswith(SIMULATED_PREFIX))


def activate_simulated_plan(user_id: str, plan_id: str, db_path: Path | str | None = None) -> dict[str, Any]:
    """Switch the account to ``plan_id`` without any payment (test mode)."""
    if plan_id not in PLANS:
        raise ValueError("El plan seleccionado no existe.")
    initialize_database(db_path)
    now = datetime.now(timezone.utc).isoformat()
    with _connect(db_path) as connection:
        if _active_real_subscription(connection, user_id):
            raise ValueError("Esta cuenta tiene una suscripción real de Mercado Pago; gestiónala desde Mercado Pago.")
        connection.execute(
            "UPDATE subscriptions SET status = 'cancelled', updated_at = ? "
            "WHERE user_id = ? AND status IN ('authorized', 'pending') AND provider_id LIKE ?",
            (now, user_id, SIMULATED_PREFIX + "%"),
        )
        connection.execute(
            "INSERT INTO subscriptions (user_id, provider_id, plan_id, status, payer_email, updated_at) "
            "VALUES (?, ?, ?, 'authorized', 'pago-simulado', ?)",
            # Microsecond-later timestamp keeps the new plan as the latest row.
            (user_id, SIMULATED_PREFIX + secrets.token_hex(12), plan_id,
             (datetime.now(timezone.utc) + timedelta(microseconds=1)).isoformat()),
        )
    return account_status(user_id, db_path)


def cancel_simulated_plan(user_id: str, db_path: Path | str | None = None) -> dict[str, Any]:
    """Return a test-mode account to the free plan."""
    initialize_database(db_path)
    with _connect(db_path) as connection:
        if _active_real_subscription(connection, user_id):
            raise ValueError("Esta cuenta tiene una suscripción real de Mercado Pago; cancélala desde Mercado Pago.")
        connection.execute(
            "UPDATE subscriptions SET status = 'cancelled', updated_at = ? "
            "WHERE user_id = ? AND status IN ('authorized', 'pending') AND provider_id LIKE ?",
            (datetime.now(timezone.utc).isoformat(), user_id, SIMULATED_PREFIX + "%"),
        )
    return account_status(user_id, db_path)


def expire_stale_pending(user_id: str, db_path: Path | str | None = None) -> int:
    """Mark checkouts never confirmed by webhook within the TTL as abandoned."""
    initialize_database(db_path)
    cutoff = (datetime.now(timezone.utc) - PENDING_CHECKOUT_TTL).isoformat()
    with _connect(db_path) as connection:
        cursor = connection.execute(
            "UPDATE subscriptions SET status = 'expired' "
            "WHERE user_id = ? AND status = 'pending' AND updated_at < ?",
            (user_id, cutoff),
        )
        return cursor.rowcount


def local_subscription_status(provider_id: str, user_id: str, db_path: Path | str | None = None) -> str:
    """Status already recorded by webhooks for this visitor's checkout. No provider call."""
    initialize_database(db_path)
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT status FROM subscriptions WHERE lower(provider_id) = lower(?) AND user_id = ?",
            (provider_id, user_id),
        ).fetchone()
    if row is None:
        return "unverified"
    return "authorized" if row["status"] == "authorized" else "pending"


def handle_webhook(query: str, body: bytes = b"") -> str:
    """Apply one signed Mercado Pago webhook. Returns a short outcome label.

    The signature covers only the resource id, request id and timestamp, not the
    status, so the status is read back from Mercado Pago with the merchant's own
    access token (a free call; Mercado Pago charges only its payment commission).
    Topics other than subscription changes are acknowledged and ignored so that
    Mercado Pago does not keep retrying them.
    """
    topic = webhook_topic(query, body)
    if topic not in SUBSCRIPTION_WEBHOOK_TYPES:
        return "ignored"
    provider_id = parse_data_id(query)
    if not provider_id:
        return "ignored"
    try:
        return refresh_preapproval(provider_id)
    except UnknownSubscription:
        # Not created by this deployment (or already removed): acknowledge, don't retry.
        return "ignored"


def refresh_preapproval(provider_id: str, db_path: Path | str | None = None) -> str:
    """Read the authoritative preapproval status after a verified webhook."""
    access_token = os.environ.get("MP_ACCESS_TOKEN")
    if not access_token:
        raise BillingNotConfigured("Mercado Pago aún no está configurado.")
    initialize_database(db_path)
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT user_id, plan_id, provider_id FROM subscriptions WHERE lower(provider_id) = lower(?)",
            (provider_id,),
        ).fetchone()
    if row is None:
        raise UnknownSubscription(provider_id)

    stored_id = row["provider_id"]
    remote = _mp_request("GET", f"/preapproval/{stored_id}", access_token)
    expected_reference = f"marketlens:{row['user_id']}:{row['plan_id']}"
    status = str(remote.get("status", "unknown"))
    if remote.get("external_reference") != expected_reference:
        raise BillingError("No se pudo validar la referencia de la suscripción.")
    with _connect(db_path) as connection:
        connection.execute(
            "UPDATE subscriptions SET status = ?, updated_at = ? WHERE provider_id = ?",
            (status, datetime.now(timezone.utc).isoformat(), stored_id),
        )
    return status


def webhook_topic(query: str, body: bytes = b"") -> str:
    from urllib.parse import parse_qs

    params = parse_qs(query)
    topic = params.get("type", params.get("topic", [""]))[0]
    if not topic and body:
        try:
            payload = json.loads(body.decode("utf-8"))
            if isinstance(payload, dict):
                topic = str(payload.get("type") or payload.get("topic") or "")
        except (UnicodeDecodeError, json.JSONDecodeError):
            topic = ""
    return topic.strip().lower()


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
    # Mercado Pago signs the lowercase form of alphanumeric ids.
    data_id = parse_data_id(query).lower()
    manifest = f"id:{data_id};request-id:{request_id};ts:{timestamp};"
    expected = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received)


def parse_data_id(query: str) -> str:
    from urllib.parse import parse_qs

    params = parse_qs(query)
    data_id = params.get("data.id", params.get("id", [""]))[0]
    return data_id.strip()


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


class UnknownSubscription(ValueError):
    """A webhook referenced a preapproval this deployment never created."""
