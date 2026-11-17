"""Tests for monthly subscription limits and the premium return metric."""

from datetime import date
import hashlib
import hmac
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from app import calculate_returns
from billing import (
    DownloadLimitReached,
    account_status,
    record_download,
    verify_webhook_signature,
)


class DownloadQuotaTests(unittest.TestCase):
    def test_free_plan_allows_five_downloads_then_blocks_sixth(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite3"
            for expected_used in range(1, 6):
                account = record_download("visitor-test", database)
                self.assertEqual(account["downloads_used"], expected_used)
                self.assertEqual(account["downloads_remaining"], 5 - expected_used)
            with self.assertRaises(DownloadLimitReached) as caught:
                record_download("visitor-test", database)
            self.assertEqual(caught.exception.account["plan_id"], "free")
            self.assertEqual(account_status("visitor-test", database)["downloads_used"], 5)

    def test_only_latest_authorized_subscription_unlocks_paid_tier(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite3"
            from billing import _connect, initialize_database

            initialize_database(database)
            with _connect(database) as connection:
                connection.execute(
                    "INSERT INTO subscriptions "
                    "(user_id, provider_id, plan_id, status, payer_email, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    ("visitor-test", "sub-1", "basic", "authorized", "test@example.com", "2026-01-01T00:00:00+00:00"),
                )
            self.assertEqual(account_status("visitor-test", database)["plan_id"], "basic")
            with _connect(database) as connection:
                connection.execute(
                    "UPDATE subscriptions SET status = ?, updated_at = ? WHERE provider_id = ?",
                    ("cancelled", "2026-02-01T00:00:00+00:00", "sub-1"),
                )
            account = account_status("visitor-test", database)
            self.assertEqual(account["plan_id"], "free")
            self.assertFalse(account["metrics_enabled"])


class PremiumMetricTests(unittest.TestCase):
    def test_calculates_cumulative_and_annualized_adjusted_return(self) -> None:
        data = pd.DataFrame(
            {
                "asset": ["GLD", "GLD"],
                "date": ["2025-01-01", "2026-01-01"],
                "close": [100.0, 108.0],
                "adj_close": [100.0, 110.0],
            }
        )
        result = calculate_returns(data)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["price_basis"], "adj_close")
        self.assertAlmostEqual(result[0]["cumulative_return_pct"], 10.0, places=6)
        self.assertAlmostEqual(result[0]["annualized_return_pct"], 10.0, delta=0.1)

    def test_skips_assets_without_two_positive_price_dates(self) -> None:
        data = pd.DataFrame(
            {"asset": ["GLD"], "date": ["2025-01-01"], "close": [100.0]}
        )
        self.assertEqual(calculate_returns(data), [])


class WebhookSignatureTests(unittest.TestCase):
    @patch("billing.time.time", return_value=1_800_000_000)
    def test_accepts_valid_mercado_pago_signature(self, _time) -> None:
        secret = "test-webhook-secret"
        timestamp = str(int(time.time()))
        request_id = "request-123"
        data_id = "subscription-456"
        manifest = f"id:{data_id};request-id:{request_id};ts:{timestamp};"
        signature = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
        headers = {"x-signature": f"ts={timestamp},v1={signature}", "x-request-id": request_id}
        self.assertTrue(
            verify_webhook_signature(headers, f"type=subscription_preapproval&data.id={data_id}", secret)
        )

    def test_rejects_missing_webhook_signature(self) -> None:
        self.assertFalse(verify_webhook_signature({}, "data.id=subscription-456", "secret"))


def _insert_subscription(database, status, updated_at, provider_id="sub-1", user_id="visitor-test"):
    from billing import _connect, initialize_database

    initialize_database(database)
    with _connect(database) as connection:
        connection.execute(
            "INSERT INTO subscriptions "
            "(user_id, provider_id, plan_id, status, payer_email, updated_at) "
            "VALUES (?, ?, 'basic', ?, 'test@example.com', ?)",
            (user_id, provider_id, status, updated_at),
        )


class PendingCheckoutTests(unittest.TestCase):
    def test_abandoned_pending_checkout_expires_after_ttl(self) -> None:
        from billing import expire_stale_pending, PENDING_CHECKOUT_TTL
        from datetime import datetime, timezone

        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite3"
            old = (datetime.now(timezone.utc) - PENDING_CHECKOUT_TTL * 2).isoformat()
            _insert_subscription(database, "pending", old)
            self.assertEqual(expire_stale_pending("visitor-test", database), 1)
            self.assertEqual(account_status("visitor-test", database)["plan_id"], "free")

    def test_recent_pending_checkout_is_kept(self) -> None:
        from billing import expire_stale_pending
        from datetime import datetime, timezone

        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite3"
            _insert_subscription(database, "pending", datetime.now(timezone.utc).isoformat())
            self.assertEqual(expire_stale_pending("visitor-test", database), 0)


class WebhookFlowTests(unittest.TestCase):
    def test_return_url_only_reads_local_status(self) -> None:
        from billing import local_subscription_status

        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite3"
            _insert_subscription(database, "pending", "2026-01-01T00:00:00+00:00", provider_id="ABC123")
            with patch("billing._mp_request") as provider:
                self.assertEqual(local_subscription_status("abc123", "visitor-test", database), "pending")
                self.assertEqual(local_subscription_status("abc123", "someone-else", database), "unverified")
                provider.assert_not_called()

    def test_non_subscription_topics_are_acknowledged_without_provider_call(self) -> None:
        from billing import handle_webhook

        with patch("billing._mp_request") as provider:
            self.assertEqual(handle_webhook("type=payment&data.id=999"), "ignored")
            self.assertEqual(handle_webhook("data.id=999", b'{"type": "subscription_authorized_payment"}'), "ignored")
            provider.assert_not_called()

    def test_unknown_preapproval_is_acknowledged(self) -> None:
        from billing import handle_webhook

        with tempfile.TemporaryDirectory() as directory, \
                patch("billing.DB_PATH", Path(directory) / "test.sqlite3"), \
                patch.dict("os.environ", {"MP_ACCESS_TOKEN": "test-token"}), \
                patch("billing._mp_request") as provider:
            self.assertEqual(handle_webhook("type=subscription_preapproval&data.id=nope"), "ignored")
            provider.assert_not_called()

    def test_subscription_webhook_activates_plan(self) -> None:
        from billing import handle_webhook

        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite3"
            _insert_subscription(database, "pending", "2026-01-01T00:00:00+00:00", provider_id="ABC123")
            remote = {"status": "authorized", "external_reference": "marketlens:visitor-test:basic"}
            with patch("billing.DB_PATH", database), \
                    patch.dict("os.environ", {"MP_ACCESS_TOKEN": "test-token"}), \
                    patch("billing._mp_request", return_value=remote) as provider:
                self.assertEqual(handle_webhook("type=subscription_preapproval&data.id=abc123"), "authorized")
                self.assertEqual(provider.call_args.args[1], "/preapproval/ABC123")
            self.assertEqual(account_status("visitor-test", database)["plan_id"], "basic")


if __name__ == "__main__":
    unittest.main()
