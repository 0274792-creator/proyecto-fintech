"""Focused tests for MarketLens query validation and normalized data output."""

from datetime import date
import unittest
from unittest.mock import patch

import pandas as pd

from app import parse_query
from market_data_download import clear_cache, download_market_data


class QueryValidationTests(unittest.TestCase):
    def test_inclusive_end_date_is_made_exclusive_for_provider(self) -> None:
        assets, start, end = parse_query(
            "assets=GLD&start=2025-01-01&end=2025-01-31"
        )
        self.assertEqual(assets, ["GLD"])
        self.assertEqual(start, "2025-01-01")
        self.assertEqual(end, "2025-02-01")

    def test_rejects_reversed_date_range(self) -> None:
        with self.assertRaisesRegex(ValueError, "posterior"):
            parse_query("assets=GLD&start=2025-02-01&end=2025-01-01")

    def test_rejects_future_end_date(self) -> None:
        future = date.today().replace(year=date.today().year + 1).isoformat()
        with self.assertRaisesRegex(ValueError, "futuro"):
            parse_query(f"assets=GLD&start=2025-01-01&end={future}")


class DataNormalizationTests(unittest.TestCase):
    def setUp(self) -> None:
        clear_cache()

    @patch("market_data_download.ticker_currency", return_value="USD")
    @patch("market_data_download.yf.download")
    def test_repeated_queries_are_served_from_cache(self, download, _currency) -> None:
        download.return_value = pd.DataFrame(
            {"Open": [1.0], "High": [1.0], "Low": [1.0], "Close": [1.0], "Volume": [1]},
            index=pd.to_datetime(["2025-01-02"]),
        )
        download_market_data(["GLD"], "2025-01-01", "2025-02-01")
        download_market_data(["GLD"], "2025-01-01", "2025-02-01")
        self.assertEqual(download.call_count, 1)
        download_market_data(["GLD"], "2025-01-01", "2025-03-01")
        self.assertEqual(download.call_count, 2)

    @patch("market_data_download.ticker_currency", return_value="USD")
    @patch("market_data_download.yf.download")
    def test_flattens_yfinance_multiindex_and_keeps_asset_metadata(self, download, _currency) -> None:
        dates = pd.to_datetime(["2025-01-02", "2025-01-03"])
        columns = pd.MultiIndex.from_tuples(
            [(name, "GLD") for name in ("Open", "High", "Low", "Close", "Volume")]
        )
        download.return_value = pd.DataFrame(
            [[10, 11, 9, 10.5, 100], [10.5, 12, 10, 11.5, 150]],
            index=dates,
            columns=columns,
        )

        result = download_market_data(["GLD"], "2025-01-01", "2025-02-01")

        self.assertEqual(result["date"].tolist(), ["2025-01-02", "2025-01-03"])
        self.assertEqual(result["asset"].tolist(), ["GLD", "GLD"])
        self.assertEqual(result["ticker"].tolist(), ["GLD", "GLD"])
        self.assertEqual(result["close"].tolist(), [10.5, 11.5])
        self.assertEqual(result["currency"].tolist(), ["USD", "USD"])
        self.assertIn("start", download.call_args.kwargs)
        self.assertEqual(download.call_args.kwargs["end"], "2025-02-01")


if __name__ == "__main__":
    unittest.main()
