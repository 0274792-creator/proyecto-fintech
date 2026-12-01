"""Tests for username/password accounts, sessions and the simulated plan checkout."""

from __future__ import annotations

import http.client
from http.cookiejar import CookieJar
from http.server import ThreadingHTTPServer
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

import accounts
import billing


class PasswordHashingTests(unittest.TestCase):
    def test_hash_verifies_only_the_right_password_and_is_salted(self) -> None:
        first = accounts.hash_password("correct horse", iterations=1000)
        second = accounts.hash_password("correct horse", iterations=1000)
        self.assertNotEqual(first, second)
        self.assertTrue(first.startswith("pbkdf2_sha256$1000$"))
        self.assertTrue(accounts.verify_password("correct horse", first))
        self.assertFalse(accounts.verify_password("wrong horse", first))
        self.assertFalse(accounts.verify_password("anything", "not-a-hash"))


class Browser:
    """A tiny HTTP client with its own cookie jar (one per simulated browser)."""

    def __init__(self, base: str) -> None:
        self.base = base
        self.jar = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.jar))

    def call(self, method: str, path: str, body: dict | None = None, origin: str | None = None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(self.base + path, data=data, method=method)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        if method == "POST":
            request.add_header("Origin", origin or self.base)
        def parse(raw: bytes):
            try:
                return json.loads(raw or b"{}")
            except ValueError:
                return {"html": raw.decode("utf-8", "replace")}
        try:
            with self.opener.open(request, timeout=10) as response:
                return response.status, parse(response.read())
        except HTTPError as error:
            return error.code, parse(error.read())


class _ServerTestCase(unittest.TestCase):
    """Runs the app on a free port against a temporary database."""

    def setUp(self) -> None:
        from app import MarketLensHandler

        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [
            patch("billing.DB_PATH", Path(self.tmp.name) / "test.sqlite3"),
            patch("accounts.PBKDF2_ITERATIONS", 1000),
            patch.dict("os.environ", {"MP_ACCESS_TOKEN": "", "MARKETLENS_PUBLIC_URL": ""}),
        ]
        for item in self.patches:
            item.start()
        accounts.reset_throttle()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), MarketLensHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()


class AccountFlowTests(_ServerTestCase):
    def test_signup_login_and_plan_follow_the_account_across_browsers(self) -> None:
        laptop = Browser(self.base)
        status, account = laptop.call("POST", "/api/auth/signup", {"username": "ana.lopez", "password": "s3guro-largo", "accept_terms": True})
        self.assertEqual(status, 201)
        self.assertEqual(account["user"], {"username": "ana.lopez"})
        self.assertEqual(account["checkout_mode"], "simulated")

        status, account = laptop.call("POST", "/api/billing/simulate", {"plan_id": "intermediate"})
        self.assertEqual(status, 200)
        self.assertEqual(account["plan_id"], "intermediate")
        self.assertTrue(account["analytics_enabled"])

        phone = Browser(self.base)
        self.assertEqual(phone.call("GET", "/api/account")[1]["plan_id"], "free")
        status, account = phone.call("POST", "/api/auth/login", {"username": "ANA.LOPEZ", "password": "s3guro-largo"})
        self.assertEqual(status, 200)
        self.assertEqual(account["plan_id"], "intermediate")

    def test_signout_returns_the_browser_to_a_free_anonymous_visitor(self) -> None:
        browser = Browser(self.base)
        browser.call("POST", "/api/auth/signup", {"username": "beto", "password": "tasa-cetes-1", "accept_terms": True})
        browser.call("POST", "/api/billing/simulate", {"plan_id": "advanced"})
        status, account = browser.call("POST", "/api/auth/logout")
        self.assertEqual(status, 200)
        self.assertIsNone(account["user"])
        self.assertEqual(account["plan_id"], "free")
        self.assertEqual(browser.call("GET", "/api/account")[1]["plan_id"], "free")

    def test_switch_and_cancel_simulated_plans(self) -> None:
        browser = Browser(self.base)
        browser.call("POST", "/api/auth/signup", {"username": "carla", "password": "tasa-cetes-2", "accept_terms": True})
        self.assertEqual(browser.call("POST", "/api/billing/simulate", {"plan_id": "basic"})[1]["plan_id"], "basic")
        self.assertEqual(browser.call("POST", "/api/billing/simulate", {"plan_id": "advanced"})[1]["plan_id"], "advanced")
        status, account = browser.call("POST", "/api/billing/cancel")
        self.assertEqual(status, 200)
        self.assertEqual(account["plan_id"], "free")
        self.assertEqual(browser.call("POST", "/api/billing/simulate", {"plan_id": "gold"})[0], 400)

    def test_rejects_duplicate_usernames_bad_input_and_wrong_passwords(self) -> None:
        browser = Browser(self.base)
        self.assertEqual(browser.call("POST", "/api/auth/signup", {"username": "dani", "password": "tasa-cetes-3", "accept_terms": True})[0], 201)
        self.assertEqual(Browser(self.base).call("POST", "/api/auth/signup", {"username": "DANI", "password": "otra-clave-9", "accept_terms": True})[0], 400)
        self.assertEqual(Browser(self.base).call("POST", "/api/auth/signup", {"username": "a b", "password": "tasa-cetes-3", "accept_terms": True})[0], 400)
        self.assertEqual(Browser(self.base).call("POST", "/api/auth/signup", {"username": "eva", "password": "corta", "accept_terms": True})[0], 400)
        status, body = Browser(self.base).call("POST", "/api/auth/login", {"username": "dani", "password": "incorrecta"})
        self.assertEqual(status, 401)
        self.assertIn("incorrectos", body["error"])
        self.assertEqual(Browser(self.base).call("POST", "/api/auth/login", {"username": "nadie", "password": "incorrecta"})[0], 401)

    def test_locks_out_after_repeated_failures(self) -> None:
        Browser(self.base).call("POST", "/api/auth/signup", {"username": "fer", "password": "tasa-cetes-4", "accept_terms": True})
        attacker = Browser(self.base)
        codes = [attacker.call("POST", "/api/auth/login", {"username": "fer", "password": f"mal-{i}-xx"})[0] for i in range(6)]
        self.assertEqual(codes[:5], [401] * 5)
        self.assertEqual(codes[5], 429)
        # Even the right password is refused during the lockout.
        self.assertEqual(attacker.call("POST", "/api/auth/login", {"username": "fer", "password": "tasa-cetes-4"})[0], 429)

    def test_plan_changes_require_sign_in_and_same_origin(self) -> None:
        anonymous = Browser(self.base)
        status, body = anonymous.call("POST", "/api/billing/simulate", {"plan_id": "basic"})
        self.assertEqual(status, 401)
        self.assertEqual(body["code"], "login_required")
        self.assertEqual(anonymous.call("POST", "/api/billing/checkout", {"plan_id": "basic", "email": "a@b.co"})[1]["code"], "login_required")
        self.assertEqual(anonymous.call("POST", "/api/auth/signup", {"username": "gaby", "password": "tasa-cetes-5", "accept_terms": True},
                                        origin="https://evil.example")[0], 403)

    def test_simulated_checkout_is_refused_when_mercado_pago_is_configured_or_not_local(self) -> None:
        browser = Browser(self.base)
        browser.call("POST", "/api/auth/signup", {"username": "hugo", "password": "tasa-cetes-6", "accept_terms": True})
        with patch.dict("os.environ", {"MP_ACCESS_TOKEN": "token", "MARKETLENS_PUBLIC_URL": "https://marketlens.example"}):
            status, account = browser.call("GET", "/api/account")
            self.assertEqual(account["checkout_mode"], "mercado_pago")
            self.assertEqual(browser.call("POST", "/api/billing/simulate", {"plan_id": "basic"})[0], 403)
        with patch("app.HOST", "0.0.0.0"):
            self.assertEqual(browser.call("GET", "/api/account")[1]["checkout_mode"], "unavailable")
            self.assertEqual(browser.call("POST", "/api/billing/simulate", {"plan_id": "basic"})[0], 403)

    def test_anonymous_downloads_carry_over_when_creating_an_account(self) -> None:
        browser = Browser(self.base)
        visitor_status, _ = browser.call("GET", "/api/account")
        visitor_id = next(c.value for c in browser.jar if c.name == "marketlens_visitor")
        billing.record_download(visitor_id)
        billing.record_download(visitor_id)
        status, account = browser.call("POST", "/api/auth/signup", {"username": "iris", "password": "tasa-cetes-7", "accept_terms": True})
        self.assertEqual(status, 201)
        self.assertEqual(account["downloads_used"], 2)


class BetaGateAndTrialTests(_ServerTestCase):

    def _silent(self, method: str, path: str, cookie: str = "") -> bool:
        """True when the server closes the connection without sending a single byte."""
        host, port = self.base.replace("http://", "").split(":")
        connection = http.client.HTTPConnection(host, int(port), timeout=10)
        try:
            connection.request(method, path, body=b"{}" if method == "POST" else None,
                               headers={"Cookie": cookie} if cookie else {})
            connection.getresponse()
            return False
        except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError):
            return True
        finally:
            connection.close()

    def test_private_beta_is_invisible_without_the_invite_link(self) -> None:
        with patch.dict("os.environ", {"MARKETLENS_BETA_TOKEN": "invite-abc-123"}):
            for method, path in [("GET", "/"), ("GET", "/api/account"), ("POST", "/api/auth/signup"),
                                 ("GET", "/no-such-page"), ("HEAD", "/"), ("OPTIONS", "/"),
                                 ("GET", "/?invite=nope"), ("POST", "/?invite=invite-abc-123")]:
                self.assertTrue(self._silent(method, path), f"{method} {path} answered an outsider")
            self.assertTrue(self._silent("GET", "/", cookie="marketlens_beta=wrong"))
            # Without Mercado Pago configured, even the webhook path is invisible.
            self.assertTrue(self._silent("POST", "/api/billing/webhook?data.id=1&type=payment"))

            guest = Browser(self.base)
            with guest.opener.open(self.base + "/?invite=invite-abc-123&x=1", timeout=10) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(response.url.endswith("/?x=1"))   # invite removed from the address
            self.assertEqual(guest.call("GET", "/api/account")[0], 200)
            self.assertEqual(guest.call("POST", "/api/auth/signup", {"username": "zed", "password": "tasa-cetes-9", "accept_terms": True})[0], 201)

        with patch.dict("os.environ", {"MARKETLENS_BETA_TOKEN": "invite-abc-123", "MP_ACCESS_TOKEN": "x",
                                       "MARKETLENS_PUBLIC_URL": "https://beta.example"}):
            # With Mercado Pago live, its webhook must stay reachable (and still needs a valid signature).
            webhook = Browser(self.base).call("POST", "/api/billing/webhook?data.id=1&type=payment", {})
            self.assertEqual(webhook[0], 401)
            self.assertTrue(self._silent("GET", "/"))

    def test_hosted_start_refuses_without_invite_and_seeds_trial_profile(self) -> None:
        import app
        with patch.dict("os.environ", {"MARKETLENS_REQUIRE_INVITE": "true", "MARKETLENS_BETA_TOKEN": ""}):
            with self.assertRaises(SystemExit):
                app._prepare_hosted_beta()
        with patch.dict("os.environ", {"MARKETLENS_REQUIRE_INVITE": "true", "MARKETLENS_BETA_TOKEN": "invite-abc-123",
                                       "MARKETLENS_TRIAL_PASSWORD": "clave-tres-789"}):
            app._prepare_hosted_beta()
        status, account = Browser(self.base).call("POST", "/api/auth/login",
                                                  {"username": "prueba.avanzada", "password": "clave-tres-789"})
        self.assertEqual(status, 200)

    def test_trial_profile_is_created_on_advanced_and_can_be_reset(self) -> None:
        from create_trial_account import create_trial

        first = create_trial("prueba.avanzada", "clave-uno-123")
        self.assertTrue(first["created"])
        self.assertEqual(first["plan"], "Avanzado")
        self.assertIsNone(first["downloads_limit"])
        again = create_trial("prueba.avanzada", "clave-dos-456")
        self.assertFalse(again["created"])
        browser = Browser(self.base)
        self.assertEqual(browser.call("POST", "/api/auth/login", {"username": "prueba.avanzada", "password": "clave-uno-123"})[0], 401)
        status, account = browser.call("POST", "/api/auth/login", {"username": "prueba.avanzada", "password": "clave-dos-456"})
        self.assertEqual(status, 200)
        self.assertEqual(account["plan_id"], "advanced")
        self.assertTrue(account["analytics_enabled"])


if __name__ == "__main__":
    unittest.main()
