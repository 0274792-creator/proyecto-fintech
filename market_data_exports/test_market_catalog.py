"""Regression tests for dynamic assets and historical mover ranking (all offline)."""
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
import json
from urllib.request import urlopen
from urllib.error import HTTPError

import pandas as pd

import app
from market_catalog import _fetch_trending, market_trending, search_assets, valid_symbol, featured_assets, FEATURED_GROUPS


class DynamicSelectionTests(TestCase):
    def test_dynamic_search_ticker_is_valid(self):
        assets, start, end = app.parse_query("assets=AAPL,GLD&start=2026-01-05&end=2026-01-09")
        self.assertEqual(assets, ["AAPL", "GLD"])
        self.assertEqual(start, "2026-01-05")
        self.assertEqual(end, "2026-01-10")

    def test_rejects_bad_symbols_and_excessive_selection(self):
        with self.assertRaises(ValueError):
            app.parse_query("assets=%3Cscript%3E&start=2026-01-05&end=2026-01-09")
        with self.assertRaises(ValueError):
            app.parse_query("assets=AAPL,AAPL&start=2026-01-05&end=2026-01-09")
        with self.assertRaises(ValueError):
            app.parse_query("assets=A,B,C,D,E,F&start=2026-01-05&end=2026-01-09")

    def test_accepts_common_exchange_suffix(self):
        self.assertTrue(valid_symbol("WALMEX.MX"))
        self.assertTrue(valid_symbol("BRK-B"))
        self.assertFalse(valid_symbol("AAPL,MSFT"))


class SearchTests(TestCase):
    @patch("market_catalog.yf.Search", create=True)
    def test_search_normalizes_and_filters(self, fake_search):
        fake_search.return_value.quotes = [
            {"symbol":"aapl","shortname":"Apple Inc.","quoteType":"EQUITY","exchange":"NMS"},
            {"symbol":"bad,name","shortname":"Unsafe","quoteType":"EQUITY"},
            {"symbol":"aapl","shortname":"Duplicate","quoteType":"EQUITY"},
            {"symbol":"aapl","shortname":"News item","quoteType":"NEWS"},
        ]
        search_assets.cache_clear()
        results = search_assets("Apple")
        self.assertEqual(results,[{"symbol":"AAPL","name":"Apple Inc.","type":"EQUITY","exchange":"NMS"}])


class TrendingTests(TestCase):
    @patch("market_catalog.yf.screen", create=True)
    def test_active_ranks_by_trading_volume(self, screen):
        screen.return_value = {"quotes": [
            {"symbol":"AAA","shortName":"Company A","quoteType":"EQUITY",
             "regularMarketVolume":300000,"regularMarketChangePercent":3.2,
             "regularMarketPrice":32.0,"currency":"USD","regularMarketTime":1794260000},
            {"symbol":"BBB","shortName":"Company B","quoteType":"EQUITY",
             "regularMarketVolume":980000,"regularMarketChangePercent":-1.5,
             "regularMarketPrice":11.0,"currency":"USD","regularMarketTime":1794260000},
            {"symbol":"AAA","shortName":"Duplicated","regularMarketVolume":1},
            {"symbol":"<>","quoteType":"EQUITY","regularMarketVolume":9000000},
            {"symbol":"SPY","quoteType":"ETF","regularMarketVolume":9000000},
            {"symbol":"MISS","quoteType":"EQUITY","regularMarketVolume":None},
        ]}
        result = _fetch_trending("active")
        self.assertEqual(screen.call_args.args, ("most_actives",))
        self.assertEqual([x["symbol"] for x in result["items"]], ["BBB","AAA"])
        self.assertEqual(result["market"],"Acciones de Estados Unidos")
        self.assertEqual(result["items"][0]["volume"],980000)

    @patch("market_catalog.yf.screen", create=True)
    def test_gainers_and_losers_rank_by_daily_percent(self, screen):
        screen.return_value = {"quotes": [
            {"symbol":"ONE","regularMarketChangePercent":7.4},
            {"symbol":"TWO","regularMarketChangePercent":-8.8},
            {"symbol":"THREE","regularMarketChangePercent":3.1},
        ]}
        self.assertEqual([i["symbol"] for i in _fetch_trending("gainers")["items"]],
                         ["ONE","THREE","TWO"])
        self.assertEqual([i["symbol"] for i in _fetch_trending("losers")["items"]],
                         ["TWO","THREE","ONE"])

    @patch("market_catalog.yf.screen", create=True)
    def test_missing_price_or_percent_is_not_replaced_with_zero(self, screen):
        screen.return_value = {"quotes": [
            {"symbol":"AAPL","regularMarketChangePercent":float("nan"),
             "regularMarketVolume":100},
            {"symbol":"MSFT","regularMarketChangePercent":None,
             "regularMarketVolume":200},
            {"symbol":"GOOG","regularMarketChangePercent":2.7,
             "regularMarketVolume":300},
        ]}
        result = _fetch_trending("gainers")
        self.assertEqual([i["symbol"] for i in result["items"]],["GOOG"])
        self.assertEqual(result["items"][0]["price"],None)

    @patch("market_catalog.yf.screen", create=True)
    def test_provider_failure_does_not_fabricate_rankings(self, screen):
        screen.side_effect = RuntimeError("rate limited")
        with self.assertRaises(RuntimeError):
            _fetch_trending("active")
        screen.side_effect = None
        screen.return_value = {}
        with self.assertRaises(RuntimeError):
            _fetch_trending("active")

    def test_trending_categories_strict(self):
        with self.assertRaises(ValueError):
            market_trending("all_world")


class SearchAndMoverHttpTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.MarketLensHandler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(1)

    @property
    def base(self):
        return f"http://127.0.0.1:{self.server.server_port}"

    @patch("app.search_assets")
    def test_search_route(self, search):
        search.return_value = [{"symbol":"AAPL","name":"Apple Inc.","type":"EQUITY","exchange":"NMS"}]
        with urlopen(self.base+"/api/search?q=Apple", timeout=3) as response:
            body=json.load(response)
        self.assertEqual(body["results"][0]["symbol"],"AAPL")

    @patch("app.market_trending")
    def test_movers_route(self, movers):
        movers.return_value = {"category":"active","as_of":"2026-11-06","items":[]}
        with urlopen(self.base+"/api/movers?category=active", timeout=3) as response:
            body=json.load(response)
        self.assertEqual(body["category"],"active")

    def test_invalid_period_is_http_400(self):
        with self.assertRaises(HTTPError) as response:
            urlopen(self.base+"/api/movers?category=all_world", timeout=3)
        self.assertEqual(response.exception.code, 400)


class FeaturedCatalogTests(TestCase):
    def test_broad_and_unique_catalog(self):
        result = featured_assets("all")
        self.assertGreaterEqual(result["count"], 120)
        self.assertEqual(result["count"], len({x["symbol"] for x in result["items"]}))
        self.assertTrue(all(valid_symbol(x["symbol"]) for x in result["items"]))
        for expected in ["AAPL", "NVDA", "TSM", "WALMEX.MX", "VOO", "^GSPC"]:
            self.assertIn(expected, {i["symbol"] for i in result["items"]})

    def test_categories_sum_to_total(self):
        total = featured_assets("all")["count"]
        self.assertEqual(total, sum(featured_assets(key)["count"] for key in FEATURED_GROUPS))
        self.assertGreaterEqual(len(FEATURED_GROUPS), 5)
        self.assertEqual(len(featured_assets("mexico")["items"]), 17)

    def test_unknown_category_is_rejected(self):
        with self.assertRaises(ValueError):
            featured_assets("unknown")

    def test_catalog_http_route(self):
        with self._server() as root:
            with urlopen(root + "/api/featured?category=etf", timeout=3) as response:
                payload = json.load(response)
        self.assertGreaterEqual(payload["count"], 30)
        self.assertEqual(payload["category"], "etf")

    def test_catalog_http_rejects_invalid(self):
        with self._server() as root:
            with self.assertRaises(HTTPError) as caught:
                urlopen(root + "/api/featured?category=cryptos", timeout=3)
            self.assertEqual(caught.exception.code, 400)

    @staticmethod
    def _server():
        from contextlib import contextmanager
        @contextmanager
        def start_server():
            server = ThreadingHTTPServer(("127.0.0.1", 0), app.MarketLensHandler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}"
            finally:
                server.shutdown()
                server.server_close()
                thread.join(1)
        return start_server()


class TrendingBreadthTests(TestCase):
    @patch("market_catalog.yf.screen", create=True)
    def test_thirty_dynamic_results(self, screen):
        screen.return_value = {"quotes": [
            {"symbol": f"STOCK{i:02}", "quoteType": "EQUITY",
             "regularMarketVolume": 1_000_000 - i*1000,
             "regularMarketChangePercent": i / 10}
            for i in range(60)
        ]}
        ranked = _fetch_trending("active")
        self.assertEqual(len(ranked["items"]), 30)
        self.assertEqual(screen.call_args.kwargs["count"], 75)
