"""Tests for v2.2 features: saved copy, currency conversion, risk-free rates,
inflation, correlations, saved comparisons and account management.

Network sources are patched out: reference data comes from the saved copy.
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import analytics
import fx
import market_data_download
import reference_data
import snapshots
from test_accounts import Browser, _ServerTestCase

_offline = patch("reference_data._fetch_live", side_effect=OSError("no network in tests"))


def setUpModule() -> None:
    _offline.start()
    reference_data.clear_cache()


def tearDownModule() -> None:
    _offline.stop()
    reference_data.clear_cache()


def prices(asset: str, values, currency: str, start: str = "2025-01-01") -> pd.DataFrame:
    dates = pd.bdate_range(start, periods=len(values)).strftime("%Y-%m-%d")
    values = np.asarray(values, dtype=float)
    return pd.DataFrame({"date": dates, "asset": asset, "ticker": asset, "currency": currency,
                         "open": values, "high": values, "low": values, "close": values,
                         "adj_close": values, "volume": 100})


class SavedCopyTests(unittest.TestCase):
    def setUp(self) -> None:
        market_data_download.clear_cache()

    def test_falls_back_to_saved_copy_when_provider_fails(self) -> None:
        with patch("market_data_download._fetch_live", return_value=None):
            data = market_data_download.download_market_data(["GLD"], "2024-01-01", "2024-03-01")
        self.assertGreater(len(data), 30)
        self.assertEqual(data.attrs["saved_copy_assets"], ["GLD"])
        self.assertEqual(data["currency"].iloc[0], "USD")
        self.assertLess(data["date"].max(), "2024-03-01")

    def test_offline_mode_never_calls_the_provider(self) -> None:
        with patch.dict("os.environ", {"MARKETLENS_OFFLINE": "true"}), \
                patch("market_data_download._fetch_live") as live:
            data = market_data_download.download_market_data(["S&P 500", "MSFT"], "2025-01-01", "2025-02-01")
        live.assert_not_called()
        self.assertEqual(sorted(data["asset"].unique()), ["MSFT", "S&P 500"])

    def test_offline_search_finds_saved_tickers(self) -> None:
        symbols = [item["symbol"] for item in snapshots.search("walmart")]
        self.assertEqual(symbols, ["WALMEX.MX"])


class CurrencyConversionTests(unittest.TestCase):
    def test_converts_usd_prices_to_mxn_with_daily_rate(self) -> None:
        data = pd.concat([prices("MSFT", [100, 110], "USD"), prices("WALMEX.MX", [60, 61], "MXN")])
        rates = pd.Series([20.0, 18.0], index=pd.to_datetime(["2025-01-01", "2025-01-02"]))
        with patch("fx.exchange_rates", return_value=(rates, False)):
            converted, notes = fx.convert_currency(data, "MXN", "2025-01-01", "2025-01-03")
        msft = converted[converted["asset"] == "MSFT"]
        self.assertEqual(msft["close"].tolist(), [2000.0, 1980.0])
        self.assertEqual(set(converted["currency"]), {"MXN"})
        self.assertEqual(msft["original_currency"].iloc[0], "USD")
        walmex = converted[converted["asset"] == "WALMEX.MX"]
        self.assertEqual(walmex["close"].tolist(), [60.0, 61.0])          # already MXN
        self.assertEqual([note["status"] for note in notes], ["converted"])

    def test_inverse_pair_is_used_when_direct_pair_missing(self) -> None:
        inverse = pd.Series([0.05], index=pd.to_datetime(["2025-01-01"]))
        with patch("fx._rate_frame", side_effect=[None, (inverse, False)]):
            rates, _ = fx.exchange_rates("MXN", "USD", "2025-01-02", None)
        self.assertAlmostEqual(rates.iloc[0], 20.0)

    def test_rejects_unsupported_currency(self) -> None:
        self.assertIsNone(fx.parse_currency("original"))
        with self.assertRaises(ValueError):
            fx.parse_currency("EUR")

    def test_saved_usd_mxn_rate_is_plausible(self) -> None:
        with patch.dict("os.environ", {"MARKETLENS_OFFLINE": "true"}):
            market_data_download.clear_cache()
            rates, saved = fx.exchange_rates("USD", "MXN", "2025-01-02", "2025-02-01")
        self.assertTrue(saved)
        self.assertTrue(15 < rates.median() < 25)


class ReferenceDataTests(unittest.TestCase):
    def test_saved_cetes_and_tbill_rates_are_available(self) -> None:
        mxn = reference_data.risk_free("MXN", "2025-01-01", "2025-12-31")
        usd = reference_data.risk_free("USD", "2025-01-01", "2025-12-31")
        self.assertTrue(2 < mxn["rate_pct"] < 15)
        self.assertTrue(0 < usd["rate_pct"] < 8)
        self.assertTrue(mxn["saved_copy"])
        self.assertIsNone(reference_data.risk_free("EUR", "2025-01-01", "2025-12-31"))

    def test_inflation_and_real_return(self) -> None:
        cpi = pd.Series([100.0, 102.0, 104.0], index=pd.to_datetime(["2025-01-01", "2025-06-01", "2025-12-01"]))
        with patch("reference_data.get_series", return_value=(cpi, False)):
            info = reference_data.inflation("MXN", "2025-01-15", "2026-03-10")
        self.assertAlmostEqual(info["inflation_pct"], 4.0)
        self.assertTrue(info["partial"])                        # data ends before March 2026
        self.assertEqual(info["through_month"], "2025-12")
        self.assertAlmostEqual(reference_data.real_return_pct(10.0, 4.0), (1.10 / 1.04 - 1) * 100)


class AnalyticsTests(unittest.TestCase):
    def test_sharpe_subtracts_the_risk_free_rate(self) -> None:
        rng = np.random.default_rng(3)
        path = 100 * np.cumprod(1 + rng.normal(0.0008, 0.01, 260))
        data = prices("MSFT", path, "USD")
        base = analytics.comprehensive_risk_metrics(data)[0]
        with_rate = analytics.comprehensive_risk_metrics(data, risk_free_rates={"USD": 5.0})[0]
        self.assertLess(with_rate["sharpe_ratio"], base["sharpe_ratio"])
        self.assertEqual(with_rate["risk_free_rate_pct"], 5.0)
        self.assertEqual(base["risk_free_rate_pct"], 0.0)

    def test_correlation_matrix(self) -> None:
        rng = np.random.default_rng(7)
        moves = rng.normal(0, 0.01, 60)
        a = 100 * np.cumprod(1 + moves)
        b = 50 * np.cumprod(1 + moves)          # same daily moves → correlation 1
        c = 80 * np.cumprod(1 - moves)          # opposite moves → about -1
        data = pd.concat([prices("A", a, "USD"), prices("B", b, "USD"), prices("C", c, "USD")])
        result = analytics.correlation_matrix(data)
        self.assertEqual(result["assets"], ["A", "B", "C"])
        self.assertAlmostEqual(result["matrix"][0][1], 1.0, places=6)
        self.assertLess(result["matrix"][0][2], -0.99)
        self.assertIsNone(analytics.correlation_matrix(prices("A", a, "USD")))


class SavedComparisonAndAccountTests(_ServerTestCase):
    def signed_in(self, username: str = "lucia") -> Browser:
        browser = Browser(self.base)
        browser.call("POST", "/api/auth/signup", {"username": username, "password": "tasa-cetes-1", "accept_terms": True})
        return browser

    def test_save_list_and_delete_comparisons(self) -> None:
        anonymous = Browser(self.base)
        self.assertEqual(anonymous.call("GET", "/api/saved")[0], 401)
        browser = self.signed_in()
        status, body = browser.call("POST", "/api/saved", {
            "name": "  Tecnología vs oro ", "assets": ["MSFT", "GLD"],
            "start": "2025-01-01", "end": "2025-06-30", "currency": "MXN"})
        self.assertEqual(status, 201)
        self.assertEqual(body["saved"]["name"], "Tecnología vs oro")
        self.assertEqual(body["saved"]["assets"], ["MSFT", "GLD"])
        saved_id = body["saved"]["id"]
        self.assertEqual(len(browser.call("GET", "/api/saved")[1]["comparisons"]), 1)
        bad = browser.call("POST", "/api/saved", {"name": "x", "assets": ["no válido!"], "start": "2025-01-01", "end": "2025-02-01"})
        self.assertEqual(bad[0], 400)
        other = self.signed_in("mario")
        self.assertEqual(other.call("POST", "/api/saved/delete", {"id": saved_id})[0], 404)   # not theirs
        status, body = browser.call("POST", "/api/saved/delete", {"id": saved_id})
        self.assertEqual((status, body["comparisons"]), (200, []))

    def test_change_password_and_delete_account(self) -> None:
        browser = self.signed_in()
        wrong = browser.call("POST", "/api/account/password", {"current_password": "nope-nope", "new_password": "nueva-clave-2"})
        self.assertEqual(wrong[0], 400)
        ok = browser.call("POST", "/api/account/password", {"current_password": "tasa-cetes-1", "new_password": "nueva-clave-2"})
        self.assertEqual(ok[0], 200)
        self.assertEqual(browser.call("GET", "/api/account")[1]["user"], {"username": "lucia"})  # still signed in
        fresh = Browser(self.base)
        self.assertEqual(fresh.call("POST", "/api/auth/login", {"username": "lucia", "password": "tasa-cetes-1"})[0], 401)
        self.assertEqual(fresh.call("POST", "/api/auth/login", {"username": "lucia", "password": "nueva-clave-2"})[0], 200)

        self.assertEqual(browser.call("POST", "/api/account/delete", {"password": "wrong-pass"})[0], 400)
        status, account = browser.call("POST", "/api/account/delete", {"password": "nueva-clave-2"})
        self.assertEqual((status, account["user"]), (200, None))
        self.assertEqual(Browser(self.base).call("POST", "/api/auth/login",
                                                 {"username": "lucia", "password": "nueva-clave-2"})[0], 401)


class SignUpRulesAndLegalPagesTests(_ServerTestCase):
    def test_sign_up_requires_accepting_terms_and_records_them(self) -> None:
        browser = Browser(self.base)
        status, body = browser.call("POST", "/api/auth/signup", {"username": "mario", "password": "tasa-cetes-1"})
        self.assertEqual(status, 400)
        self.assertIn("Términos", body["error"])
        status, _ = browser.call("POST", "/api/auth/signup",
                                 {"username": "mario", "password": "tasa-cetes-1", "accept_terms": True})
        self.assertEqual(status, 201)
        import accounts
        with accounts._connect() as connection:
            row = connection.execute("SELECT terms_version, terms_accepted_at FROM users WHERE username = 'mario'").fetchone()
        self.assertEqual(row["terms_version"], accounts.TERMS_VERSION)
        self.assertTrue(row["terms_accepted_at"])

    def test_password_rule_goes_beyond_length(self) -> None:
        def sign_up(username: str, password: str) -> int:
            return Browser(self.base).call("POST", "/api/auth/signup",
                                           {"username": username, "password": password, "accept_terms": True})[0]
        self.assertEqual(sign_up("nora", "solamenteletras"), 400)     # no number
        self.assertEqual(sign_up("nora", "1234567890"), 400)          # no letter
        self.assertEqual(sign_up("nora", "nora-2026-x"), 400)         # contains the username
        self.assertEqual(sign_up("nora", "Contrasena-2026"), 400)     # common word plus digits
        self.assertEqual(sign_up("nora", "oro-vs-sp500"), 201)

    def test_privacy_notice_and_terms_are_public_pages(self) -> None:
        for path, text in [("/privacidad", "derechos ARCO"), ("/terminos", "IVA incluido")]:
            status, body = Browser(self.base).call("GET", path)
            self.assertEqual(status, 200)
            self.assertIn(text, body["html"])


if __name__ == "__main__":
    unittest.main()
