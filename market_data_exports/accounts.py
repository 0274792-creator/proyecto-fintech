"""MarketLens user accounts: username/password sign-in with server-side sessions.

Passwords are stored only as salted PBKDF2-SHA256 hashes. Sessions are random
tokens kept in an HttpOnly cookie; only a SHA-256 of each token is stored, so a
copy of the database cannot be replayed as a login. Each account owns a
``billing_id`` that keys its monthly quota and subscription, so a plan follows
the account to any browser instead of being tied to one cookie.
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Any

import billing
from billing import _connect, initialize_database

PBKDF2_ITERATIONS = 600_000
SESSION_TTL = timedelta(days=30)
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
MIN_PASSWORD, MAX_PASSWORD = 8, 128
# Version of the terms and privacy notice a new account accepts (stored with the account).
TERMS_VERSION = "2026-11"
# Words people pick first. A password that is only one of these plus digits or
# symbols ("contrasena-1", "Password2026!") is refused.
COMMON_PASSWORDS = frozenset({
    "password", "contrasena", "contraseña", "qwerty", "qwertyuiop", "abc", "abcdef", "iloveyou",
    "admin", "letmein", "welcome", "bienvenido", "marketlens", "mexico", "hola", "holamundo",
    "teamo", "usuario", "user", "test", "prueba", "secreto", "clave",
})
# Failed sign-ins allowed per (username, client) inside the window before a lockout.
MAX_FAILURES, FAILURE_WINDOW_SECONDS = 5, 15 * 60

_initialized: set[str] = set()
_init_lock = threading.Lock()
_failures: dict[tuple[str, str], list[float]] = {}
_failures_lock = threading.Lock()


class AuthError(ValueError):
    """User-facing authentication problem (safe to show)."""


class TooManyAttempts(AuthError):
    pass


def initialize_accounts(db_path: Path | str | None = None) -> None:
    initialize_database(db_path)
    key = str(Path(db_path) if db_path is not None else billing.DB_PATH)
    with _init_lock:
        if key in _initialized and Path(key).exists():
            return
        with _connect(db_path) as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    billing_id TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS saved_comparisons (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    assets TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    currency TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS saved_comparisons_user ON saved_comparisons(user_id);
                """
            )
            columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
            if "terms_version" not in columns:
                connection.execute("ALTER TABLE users ADD COLUMN terms_version TEXT")
            if "terms_accepted_at" not in columns:
                connection.execute("ALTER TABLE users ADD COLUMN terms_accepted_at TEXT")
        _initialized.add(key)


# ---------- passwords ----------

def hash_password(password: str, iterations: int | None = None) -> str:
    rounds = iterations or PBKDF2_ITERATIONS
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return "pbkdf2_sha256${}${}${}".format(
        rounds, base64.b64encode(salt).decode(), base64.b64encode(digest).decode()
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, rounds, salt_b64, digest_b64 = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), base64.b64decode(salt_b64), int(rounds)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# A fixed hash so unknown usernames cost the same time as wrong passwords.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16), iterations=PBKDF2_ITERATIONS)


def check_password_rule(password: str, username: str = "") -> None:
    """New passwords: 8-128 characters, at least one letter and one number, and not
    built on the username or a very common password."""
    if not isinstance(password, str) or not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise AuthError(f"La contraseña debe tener de {MIN_PASSWORD} a {MAX_PASSWORD} caracteres.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise AuthError("La contraseña debe incluir al menos una letra y un número.")
    lowered = password.lower()
    if username and len(username) >= 3 and username.strip().lower() in lowered:
        raise AuthError("La contraseña no puede contener tu nombre de usuario.")
    if "".join(ch for ch in lowered if ch.isalpha()) in COMMON_PASSWORDS:
        raise AuthError("Esa contraseña es demasiado común. Elige otra.")


def _validate(username: str, password: str) -> tuple[str, str]:
    username = (username or "").strip()
    if not USERNAME_PATTERN.fullmatch(username):
        raise AuthError("El usuario debe tener de 3 a 32 caracteres: letras, números, punto, guion o guion bajo.")
    check_password_rule(password, username)
    return username, password


# ---------- throttling ----------

def _throttle_key(username: str, client: str) -> tuple[str, str]:
    return (username.strip().lower(), client)


def _check_throttle(username: str, client: str) -> None:
    now = time.monotonic()
    with _failures_lock:
        recent = [t for t in _failures.get(_throttle_key(username, client), []) if now - t < FAILURE_WINDOW_SECONDS]
        _failures[_throttle_key(username, client)] = recent
        if len(recent) >= MAX_FAILURES:
            minutes = int(FAILURE_WINDOW_SECONDS // 60)
            raise TooManyAttempts(f"Demasiados intentos. Espera {minutes} minutos e inténtalo de nuevo.")


def _record_failure(username: str, client: str) -> None:
    with _failures_lock:
        _failures.setdefault(_throttle_key(username, client), []).append(time.monotonic())


def _clear_failures(username: str, client: str) -> None:
    with _failures_lock:
        _failures.pop(_throttle_key(username, client), None)


def reset_throttle() -> None:
    with _failures_lock:
        _failures.clear()


# ---------- accounts and sessions ----------

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _billing_id_taken(connection, billing_id: str) -> bool:
    return connection.execute("SELECT 1 FROM users WHERE billing_id = ?", (billing_id,)).fetchone() is not None


def is_account_billing_id(billing_id: str, db_path: Path | str | None = None) -> bool:
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        return _billing_id_taken(connection, billing_id)


def create_account(
    username: str, password: str, visitor_id: str | None = None, db_path: Path | str | None = None,
    terms_version: str | None = None,
) -> dict[str, Any]:
    """Create an account. The current anonymous visitor's usage/plan carries over when unclaimed.
    ``terms_version`` records which terms and privacy notice the person accepted at sign-up."""
    username, password = _validate(username, password)
    initialize_accounts(db_path)
    password_hash = hash_password(password)
    with _connect(db_path) as connection:
        if connection.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise AuthError("Ese nombre de usuario ya existe. Elige otro o inicia sesión.")
        billing_id = visitor_id if visitor_id and not _billing_id_taken(connection, visitor_id) else secrets.token_urlsafe(32)
        cursor = connection.execute(
            "INSERT INTO users (username, password_hash, billing_id, created_at, terms_version, terms_accepted_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (username, password_hash, billing_id, _now().isoformat(),
             terms_version, _now().isoformat() if terms_version else None),
        )
        user_id = cursor.lastrowid
    return {"id": user_id, "username": username, "billing_id": billing_id}


def authenticate(username: str, password: str, client: str = "-", db_path: Path | str | None = None) -> dict[str, Any]:
    _check_throttle(username or "", client)
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT id, username, password_hash, billing_id FROM users WHERE username = ?",
            ((username or "").strip(),),
        ).fetchone()
    valid = verify_password(password or "", row["password_hash"] if row else _DUMMY_HASH)
    if not row or not valid:
        _record_failure(username or "", client)
        raise AuthError("Usuario o contraseña incorrectos.")
    _clear_failures(username, client)
    return {"id": row["id"], "username": row["username"], "billing_id": row["billing_id"]}


def create_session(user_id: int, db_path: Path | str | None = None) -> str:
    initialize_accounts(db_path)
    token = secrets.token_urlsafe(32)
    now = _now()
    with _connect(db_path) as connection:
        connection.execute("DELETE FROM sessions WHERE expires_at < ?", (now.isoformat(),))
        connection.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (_token_hash(token), user_id, now.isoformat(), (now + SESSION_TTL).isoformat()),
        )
    return token


def session_user(token: str | None, db_path: Path | str | None = None) -> dict[str, Any] | None:
    if not token or len(token) > 128:
        return None
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT u.id, u.username, u.billing_id, s.expires_at FROM sessions s "
            "JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
            (_token_hash(token),),
        ).fetchone()
    if row is None or row["expires_at"] < _now().isoformat():
        return None
    return {"id": row["id"], "username": row["username"], "billing_id": row["billing_id"]}


def end_session(token: str | None, db_path: Path | str | None = None) -> None:
    if not token:
        return
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        connection.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


# ---------- account management ----------

def change_password(user_id: int, current_password: str, new_password: str,
                    keep_token: str | None = None, db_path: Path | str | None = None) -> None:
    """Change the password after checking the current one; other sessions are signed out."""
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        row = connection.execute("SELECT username, password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
        check_password_rule(new_password, row["username"] if row else "")
        if row is None or not verify_password(current_password or "", row["password_hash"]):
            raise AuthError("La contraseña actual no es correcta.")
        if verify_password(new_password, row["password_hash"]):
            raise AuthError("La nueva contraseña debe ser distinta de la actual.")
        connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), user_id))
        keep = _token_hash(keep_token) if keep_token else ""
        connection.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?", (user_id, keep))


def delete_account(user_id: int, password: str, db_path: Path | str | None = None) -> None:
    """Permanently delete the account, its sessions and saved comparisons (password required)."""
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        row = connection.execute("SELECT password_hash, billing_id FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None or not verify_password(password or "", row["password_hash"]):
            raise AuthError("La contraseña no es correcta.")
        connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        connection.execute("DELETE FROM saved_comparisons WHERE user_id = ?", (user_id,))
        connection.execute("DELETE FROM users WHERE id = ?", (user_id,))


# ---------- saved comparisons ----------

MAX_SAVED_COMPARISONS = 20


def list_comparisons(user_id: int, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT id, name, assets, start_date, end_date, currency, created_at FROM saved_comparisons "
            "WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()
    return [{"id": row["id"], "name": row["name"], "assets": row["assets"].split("\n"),
             "start": row["start_date"], "end": row["end_date"], "currency": row["currency"],
             "created_at": row["created_at"]} for row in rows]


def save_comparison(user_id: int, name: str, assets: list[str], start: str, end: str,
                    currency: str = "", db_path: Path | str | None = None) -> dict[str, Any]:
    """Save a validated selection. The caller validates assets and dates."""
    name = " ".join((name or "").split())[:60]
    if not name:
        raise AuthError("Ponle un nombre a la comparación.")
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM saved_comparisons WHERE user_id = ?", (user_id,)).fetchone()[0]
        if count >= MAX_SAVED_COMPARISONS:
            raise AuthError(f"Puedes guardar hasta {MAX_SAVED_COMPARISONS} comparaciones. Borra una para guardar otra.")
        cursor = connection.execute(
            "INSERT INTO saved_comparisons (user_id, name, assets, start_date, end_date, currency, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, name, "\n".join(assets), start, end, currency or "", _now().isoformat()))
        comparison_id = cursor.lastrowid
    return {"id": comparison_id, "name": name, "assets": assets, "start": start, "end": end, "currency": currency or ""}


def delete_comparison(user_id: int, comparison_id: int, db_path: Path | str | None = None) -> bool:
    initialize_accounts(db_path)
    with _connect(db_path) as connection:
        cursor = connection.execute("DELETE FROM saved_comparisons WHERE id = ? AND user_id = ?",
                                    (comparison_id, user_id))
    return cursor.rowcount > 0
