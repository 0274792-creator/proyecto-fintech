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


if __name__ == "__main__":
    unittest.main()
