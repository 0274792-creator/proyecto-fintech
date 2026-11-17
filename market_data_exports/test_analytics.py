"""Tests for descriptive chart-pattern and historical-scenario calculations."""

import unittest

import numpy as np
import pandas as pd

from analytics import comprehensive_risk_metrics, detect_chart_patterns, historical_scenarios


def triangle_frame(length: int = 72) -> pd.DataFrame:
    rows = []
    highs = []
    lows = []
    for index in range(length):
        cycle, position = divmod(index, 6)
        high = 120 - cycle * 1.4
        low = 80 + cycle * 1.4
        close = (high + low) / 2
        if position == 1:
            high_value = high
            low_value = close - 1
        elif position == 3:
            high_value = close + 1
            low_value = low
        else:
            high_value = close + 1
            low_value = close - 1
        rows.append(
            {
                "date": pd.Timestamp("2025-01-01") + pd.Timedelta(days=index),
                "open": close - 0.3,
                "high": high_value,
                "low": low_value,
                "close": close,
            }
        )
        highs.append(high_value)
        lows.append(low_value)
    return pd.DataFrame(rows)


class ChartPatternTests(unittest.TestCase):
    def test_detects_converging_triangle_from_local_extrema(self) -> None:
        result = detect_chart_patterns(triangle_frame())
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["pattern"], "Triángulo simétrico")
        self.assertIn("heurística", result[0]["evidence"])
        self.assertIn("No validada", result[0]["confidence"])

    def test_does_not_claim_pattern_from_short_history(self) -> None:
        self.assertEqual(detect_chart_patterns(triangle_frame(12)), [])

    def test_scenarios_use_rolling_historical_windows_and_adjusted_closes(self) -> None:
        data = pd.DataFrame(
            {
                "asset": ["GLD"] * 80,
                "close": np.linspace(100, 120, 80),
                "adj_close": np.linspace(100, 125, 80),
            }
        )
        result = historical_scenarios(data)
        self.assertEqual([item["horizon_sessions"] for item in result], [21, 63])
        self.assertEqual(result[0]["historical_windows"], 59)
        self.assertEqual(result[0]["price_basis"], "adj_close")
        self.assertEqual(result[0]["method"], "Cuantiles empíricos de ventanas históricas solapadas")


class ComprehensiveRiskMetricTests(unittest.TestCase):
    def test_calculates_risk_and_beta_against_sp500(self) -> None:
        benchmark_returns = np.resize(np.array([0.01, -0.005, 0.003, -0.002]), 80)
        asset_returns = benchmark_returns * 2
        benchmark_prices = 100 * np.cumprod(np.concatenate(([1.0], 1 + benchmark_returns)))
        asset_prices = 50 * np.cumprod(np.concatenate(([1.0], 1 + asset_returns)))
        dates = pd.bdate_range("2025-01-01", periods=len(benchmark_prices))
        data = pd.DataFrame(
            {
                "asset": ["S&P 500"] * len(dates) + ["GLD"] * len(dates),
                "date": list(dates) + list(dates),
                "close": np.concatenate([benchmark_prices, asset_prices]),
                "adj_close": np.concatenate([benchmark_prices, asset_prices]),
            }
        )

        metrics = {item["asset"]: item for item in comprehensive_risk_metrics(data)}
        asset = metrics["GLD"]
        self.assertAlmostEqual(asset["beta_vs_benchmark"], 2.0, places=8)
        self.assertAlmostEqual(asset["cumulative_return_pct"], (asset_prices[-1] / asset_prices[0] - 1) * 100)
        self.assertGreater(asset["annualized_volatility_pct"], 0)
        self.assertLessEqual(asset["max_drawdown_pct"], 0)
        self.assertIsNotNone(asset["historical_var_95_1d_pct"])
        self.assertEqual(asset["benchmark_asset"], "S&P 500")

        # Same data, but the asset is quoted in MXN and the benchmark in USD.
        data["currency"] = np.where(data["asset"] == "S&P 500", "USD", "MXN")
        mixed = {item["asset"]: item for item in comprehensive_risk_metrics(data)}["GLD"]
        self.assertIsNone(mixed["beta_vs_benchmark"])
        self.assertIsNone(mixed["alpha_annualized_rf0_pct"])
        self.assertIn("MXN vs USD", mixed["beta_omitted_reason"])
        self.assertIsNotNone(mixed["annualized_volatility_pct"])

    def test_beta_and_alpha_are_not_reported_with_insufficient_benchmark_history(self) -> None:
        data = pd.DataFrame(
            {
                "asset": ["S&P 500"] * 10 + ["GLD"] * 10,
                "date": list(pd.bdate_range("2025-01-01", periods=10)) * 2,
                "close": list(np.arange(100, 110)) + list(np.arange(50, 60)),
                "adj_close": list(np.arange(100, 110)) + list(np.arange(50, 60)),
            }
        )
        metrics = {item["asset"]: item for item in comprehensive_risk_metrics(data)}
        self.assertIsNone(metrics["GLD"]["beta_vs_benchmark"])
        self.assertIsNone(metrics["GLD"]["alpha_annualized_rf0_pct"])
        self.assertEqual(metrics["GLD"]["benchmark_observations"], 9)


if __name__ == "__main__":
    unittest.main()
