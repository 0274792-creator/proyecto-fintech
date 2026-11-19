"""Saved copies of market and reference data, so MarketLens keeps working offline.

The app always tries the live source first. When it fails (no internet, Yahoo
Finance throttling) or when ``MARKETLENS_OFFLINE=true``, it reads the saved copy
in ``snapshots/`` instead and tells the user the data comes from a saved copy and
when it was saved. Refresh the copy with ``python update_snapshots.py``.
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

SNAPSHOT_DIR = Path(__file__).with_name("snapshots")
MARKET_DIR = SNAPSHOT_DIR / "market"
REFERENCE_DIR = SNAPSHOT_DIR / "reference"
MANIFEST_PATH = SNAPSHOT_DIR / "manifest.json"

# Tickers saved for offline demos: the default assets, the presentation examples,
# well-known US and Mexican stocks, and the USD/MXN exchange rate.
DEMO_TICKERS: dict[str, str] = {
    "^GSPC": "S&P 500",
    "^IXIC": "Nasdaq Composite",
    "^MXX": "S&P/BMV IPC (México)",
    "GLD": "SPDR Gold Shares",
    "MSFT": "Microsoft",
    "AAPL": "Apple",
    "NVDA": "NVIDIA",
    "JPM": "JPMorgan Chase",
    "XOM": "Exxon Mobil",
    "WALMEX.MX": "Walmart de México",
    "AMXB.MX": "América Móvil",
    "GFNORTEO.MX": "Banorte",
    "USDMXN=X": "Dólar / peso mexicano",
}


def offline_mode() -> bool:
    return os.environ.get("MARKETLENS_OFFLINE", "").strip().lower() in {"1", "true", "yes", "on"}


def ticker_file(ticker: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9.-]", "_", ticker.upper())
    return MARKET_DIR / f"{safe}.csv"


@lru_cache(maxsize=1)
def manifest() -> dict:
    try:
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def saved_on() -> str | None:
    """ISO date the saved copy was last refreshed."""
    return manifest().get("updated")


@lru_cache(maxsize=64)
def _read_ticker(ticker: str) -> pd.DataFrame | None:
    path = ticker_file(ticker)
    if not path.exists():
        return None
    frame = pd.read_csv(path, dtype={"date": str})
    return frame if not frame.empty else None


def load_ticker(ticker: str, start: str | None, end: str | None) -> pd.DataFrame | None:
    """Saved daily rows for one ticker in [start, end) (end exclusive, like yfinance)."""
    frame = _read_ticker(ticker)
    if frame is None:
        return None
    rows = frame
    if start:
        rows = rows[rows["date"] >= start]
    if end:
        rows = rows[rows["date"] < end]
    return rows.copy() if not rows.empty else None


def search(term: str) -> list[dict]:
    """Offline search over the saved tickers, by symbol or name."""
    needle = term.strip().lower()
    results = []
    for symbol, name in DEMO_TICKERS.items():
        if symbol.endswith("=X") or not ticker_file(symbol).exists():
            continue
        if needle in symbol.lower() or needle in name.lower():
            results.append({"symbol": symbol, "name": name, "type": "COPIA GUARDADA", "exchange": "Sin conexión"})
    return results


def load_reference(key: str) -> pd.Series | None:
    path = REFERENCE_DIR / f"{key}.csv"
    if not path.exists():
        return None
    frame = pd.read_csv(path)
    if frame.empty:
        return None
    series = pd.Series(pd.to_numeric(frame["value"], errors="coerce").values,
                       index=pd.to_datetime(frame["date"]), name=key).dropna()
    return series.sort_index()


def save_reference(key: str, series: pd.Series) -> None:
    REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
    series = series[series.index >= pd.Timestamp("2000-01-01")]  # enough history, small files
    pd.DataFrame({"date": series.index.strftime("%Y-%m-%d"), "value": series.values}).to_csv(
        REFERENCE_DIR / f"{key}.csv", index=False)


def clear_cache() -> None:
    manifest.cache_clear()
    _read_ticker.cache_clear()
