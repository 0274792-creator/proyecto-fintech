"""Tests for the MarketLens comparative report, using synthetic market data."""
from datetime import date
from html.parser import HTMLParser
import unittest
from unittest.mock import patch

import pandas as pd

from analytics import historical_scenarios
import reference_data

_offline = patch("reference_data._fetch_live", side_effect=OSError("no network in tests"))


def setUpModule() -> None:
    _offline.start()
    reference_data.clear_cache()


def tearDownModule() -> None:
    _offline.stop()
    reference_data.clear_cache()

from reports import build_comparison_report, render_report_html


def fixture_data(days=70, missing=None):
    """Synthetic values, not market observations."""
    dates = pd.bdate_range("2025-01-02", periods=days)
    rows = []
    for name, start, slope in [("S&P 500", 100.0, 0.5), ("GLD", 70.0, -0.05)]:
        for idx, day in enumerate(dates):
            if missing is not None and (name, idx) in missing:
                continue
            rows.append({
                "date": day.strftime("%Y-%m-%d"),
                "asset": name,
                "close": start + idx * slope,
                "adj_close": (start + idx * slope) * 0.98,
            })
    return pd.DataFrame(rows)


class ReportTests(unittest.TestCase):
    def test_comparison_uses_same_dates_and_baseline_100(self):
        missing = {("GLD", 3), ("S&P 500", 9)}
        report = build_comparison_report(
            fixture_data(70, missing), ["S&P 500", "GLD"],
            "2025-01-01", "2025-04-30"
        )
        self.assertEqual(report["common_sessions"], 68)
        self.assertEqual(report["normalized"]["S&P 500"][0], 100.0)
        self.assertEqual(report["normalized"]["GLD"][0], 100.0)
        self.assertEqual(len(report["dates"]), 68)
        self.assertEqual({a["asset"] for a in report["assets"]}, {"S&P 500", "GLD"})
        self.assertGreater(report["assets"][0]["cumulative_return_pct"], 0)
        self.assertLess(report["assets"][1]["cumulative_return_pct"], 0)

    def test_does_not_include_unrequested_benchmark(self):
        data = fixture_data()
        report = build_comparison_report(data, ["GLD", "S&P 500"], "2025-01-01", "2025-04-30")
        self.assertEqual([a["asset"] for a in report["assets"]], ["GLD", "S&P 500"])

    def test_missing_asset_is_error_not_silent_comparison(self):
        with self.assertRaisesRegex(ValueError, "No se encontraron datos"):
            build_comparison_report(fixture_data(), ["GLD", "Solera"], "2025-01-01", "2025-04-30")

    def test_no_overlapping_dates_is_error(self):
        data = fixture_data()
        mask = ((data["asset"] == "GLD") & (data["date"] < "2025-03-01")) | (
            (data["asset"] == "S&P 500") & (data["date"] > "2025-04-01")
        )
        with self.assertRaisesRegex(ValueError, "coincidentes"):
            build_comparison_report(data.loc[mask], ["S&P 500", "GLD"], "2025-01-01", "2025-04-30")

    def test_incorrect_number_of_assets(self):
        with self.assertRaisesRegex(ValueError, "2 o 3"):
            build_comparison_report(fixture_data(), ["GLD"], "2025-01-01", "2025-04-30")

    def test_html_contains_print_button_and_documentation(self):
        report = build_comparison_report(fixture_data(), ["GLD", "S&P 500"], "2025-01-01", "2025-04-30")
        html = render_report_html(report)
        self.assertIn("window.print()", html)
        self.assertIn("Rendimiento y riesgo comparados", html)
        self.assertIn("Yahoo Finance mediante yfinance", html)
        self.assertIn("<svg", html)
        self.assertIn("No se incluyen impuestos", html)

    def test_escapes_generated_asset_name(self):
        fake_name = "<img src=x onerror=alert(1)>"
        data = fixture_data()
        data["asset"] = data["asset"].replace({"S&P 500": fake_name})
        report = build_comparison_report(data, [fake_name, "GLD"], "2025-01-01", "2025-04-30")
        html = render_report_html(report)
        self.assertNotIn(fake_name, html)
        self.assertIn("&lt;img", html)

    def test_scenarios_sort_time_before_calculating(self):
        dates = pd.bdate_range("2025-01-01", periods=35)
        chronological = pd.DataFrame({
            "date": dates.strftime("%Y-%m-%d"), "asset": "GLD",
            "close": [100 + idx for idx in range(35)]
        })
        first = historical_scenarios(chronological)
        reversed_result = historical_scenarios(chronological.iloc[::-1])
        for left, right in zip(first, reversed_result):
            self.assertAlmostEqual(left["median_return_pct"], right["median_return_pct"])


class ReportGatingTests(unittest.TestCase):
    def _report(self):
        return build_comparison_report(fixture_data(), ["GLD", "S&P 500"], "2025-01-01", "2025-04-30")

    def test_basic_plan_sees_returns_but_not_risk(self):
        html = render_report_html(self._report(), {"returns": True, "risk": False})
        self.assertIn("CAGR anual", html)
        self.assertNotIn("Volatilidad anual", html)
        self.assertNotIn("Sharpe (rf=0)", html)
        self.assertIn("plan Intermedio o superior", html)

    def test_free_plan_sees_chart_only(self):
        html = render_report_html(self._report(), {"returns": False, "risk": False})
        self.assertIn("<svg", html)
        self.assertNotIn("<table>", html)
        self.assertNotIn("mayor rendimiento acumulado", html)

    def test_mixed_currencies_are_flagged(self):
        data = fixture_data()
        data["currency"] = data["asset"].map({"GLD": "MXN", "S&P 500": "USD"})
        report = build_comparison_report(data, ["GLD", "S&P 500"], "2025-01-01", "2025-04-30")
        self.assertTrue(report["mixed_currencies"])
        self.assertIn("Monedas distintas", render_report_html(report))

    def test_same_currency_is_not_flagged(self):
        data = fixture_data()
        data["currency"] = "USD"
        report = build_comparison_report(data, ["GLD", "S&P 500"], "2025-01-01", "2025-04-30")
        self.assertFalse(report["mixed_currencies"])
        self.assertNotIn("Monedas distintas", render_report_html(report))


class ReportHTTPTests(unittest.TestCase):
    def test_report_route_returns_printable_html_with_mocked_data(self):
        from http.server import ThreadingHTTPServer
        import threading
        from urllib.request import urlopen
        from app import MarketLensHandler
        srv = ThreadingHTTPServer(("127.0.0.1", 0), MarketLensHandler)
        worker = threading.Thread(target=srv.serve_forever, daemon=True)
        worker.start()
        try:
            paid = {"metrics_enabled": True, "analytics_enabled": True}
            free = {"metrics_enabled": False, "analytics_enabled": False}
            url = f"http://127.0.0.1:{srv.server_port}/informe?assets=GLD,S%26P%20500&start=2025-01-01&end=2025-04-30"
            with patch("app.download_market_data", return_value=fixture_data()), \
                    patch("app.account_status", return_value=paid):
                with urlopen(url, timeout=5) as response:
                    html = response.read().decode("utf-8")
                    self.assertEqual(response.status, 200)
                    self.assertIn("Rendimiento y riesgo comparados", html)
                    self.assertIn("Sharpe (rf=0)", html)
                    self.assertIn("window.print()", html)
                    self.assertEqual(response.headers.get("Cache-Control"), "no-store")
            with patch("app.download_market_data", return_value=fixture_data()), \
                    patch("app.account_status", return_value=free), \
                    patch("app.DEMO_MODE", False):
                with urlopen(url, timeout=5) as response:
                    html = response.read().decode("utf-8")
                    self.assertEqual(response.status, 200)
                    self.assertNotIn("Sharpe (rf=0)", html)
                    self.assertNotIn("CAGR anual", html)
                    self.assertIn("plan Básico o superior", html)
        finally:
            srv.shutdown()
            srv.server_close()
            worker.join(timeout=2)

    def test_report_route_rejects_single_asset(self):
        from http.server import ThreadingHTTPServer
        import threading
        from urllib.request import urlopen
        from urllib.error import HTTPError
        from app import MarketLensHandler
        srv = ThreadingHTTPServer(("127.0.0.1", 0), MarketLensHandler)
        worker = threading.Thread(target=srv.serve_forever, daemon=True)
        worker.start()
        try:
            url = f"http://127.0.0.1:{srv.server_port}/informe?assets=GLD&start=2025-01-01&end=2025-04-30"
            with self.assertRaises(HTTPError) as err:
                urlopen(url, timeout=5)
            self.assertEqual(err.exception.code, 400)
        finally:
            srv.shutdown()
            srv.server_close()
            worker.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
