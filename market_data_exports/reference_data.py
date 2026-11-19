"""Free reference data: risk-free rates and consumer-price inflation.

Sources (public, free, no API key):
- CETES: Mexico treasury-bill rate, monthly average (IMF International Financial
  Statistics via FRED, series INTGSTMXM193N).
- US T-bill: 3-month Treasury bill, daily (FRED, series DTB3).
- Inflation: monthly consumer price index for Mexico (INPC) and the United States
  (IMF CPI dataset, all items).

Values are cached in memory for 12 hours. If a source is unreachable, or
MARKETLENS_OFFLINE=true, the saved copy in snapshots/reference is used.
"""

from __future__ import annotations

import io
import json
import threading
import time
from datetime import date
from urllib.request import Request, urlopen

import pandas as pd

import snapshots

FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
IMF_CPI = ("https://api.imf.org/external/sdmx/2.1/data/IMF.STA,CPI/"
           "{country}.CPI._T.IX.M?startPeriod=2015-01")
USER_AGENT = "MarketLens/2.1"

SERIES = {
    "rf_MXN": {"kind": "fred", "id": "INTGSTMXM193N",
               "label": "CETES (tasa de bonos del Tesoro de México, promedio mensual)"},
    "rf_USD": {"kind": "fred", "id": "DTB3",
               "label": "T-bill de EE. UU. a 3 meses"},
    "cpi_MXN": {"kind": "imf", "id": "MEX", "label": "INPC de México (FMI)"},
    "cpi_USD": {"kind": "imf", "id": "USA", "label": "IPC de EE. UU. (FMI)"},
}
CACHE_SECONDS = 12 * 3600
FALLBACK_CACHE_SECONDS = 30 * 60
TIMEOUT_SECONDS = 15

_cache: dict[str, tuple[float, pd.Series, bool]] = {}
_lock = threading.Lock()


def _get(url: str, accept: str = "*/*") -> bytes:
    """Download with a browser-like TLS client (curl_cffi, installed with yfinance).

    FRED drops plain Python TLS connections, so the standard library is only a fallback.
    """
    try:
        from curl_cffi import requests as browser_requests
        response = browser_requests.get(url, impersonate="chrome", timeout=TIMEOUT_SECONDS,
                                        headers={"Accept": accept})
        response.raise_for_status()
        return response.content
    except ImportError:
        pass
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read()


def fetch_fred(series_id: str) -> pd.Series:
    frame = pd.read_csv(io.BytesIO(_get(FRED_CSV.format(series=series_id))))
    values = pd.to_numeric(frame.iloc[:, 1], errors="coerce")
    series = pd.Series(values.values, index=pd.to_datetime(frame.iloc[:, 0]), name=series_id).dropna()
    if series.empty:
        raise ValueError(f"FRED returned no values for {series_id}")
    return series.sort_index()


def fetch_imf_cpi(country: str) -> pd.Series:
    payload = json.loads(_get(IMF_CPI.format(country=country), accept="application/json"))
    periods = [value["id"] for value in payload["structure"]["dimensions"]["observation"][0]["values"]]
    observations = next(iter(payload["dataSets"][0]["series"].values()))["observations"]
    points = {}
    for position, observation in observations.items():
        period = periods[int(position)]            # e.g. "2026-M09"
        year, month = period.split("-M")
        if observation and observation[0] is not None:
            points[pd.Timestamp(int(year), int(month), 1)] = float(observation[0])
    if not points:
        raise ValueError(f"IMF returned no CPI values for {country}")
    return pd.Series(points, name=f"cpi_{country}").sort_index()


def _fetch_live(key: str) -> pd.Series:
    spec = SERIES[key]
    return fetch_fred(spec["id"]) if spec["kind"] == "fred" else fetch_imf_cpi(spec["id"])


def get_series(key: str) -> tuple[pd.Series | None, bool]:
    """(series, from_saved_copy). Live first, saved copy as fallback."""
    now = time.monotonic()
    with _lock:
        cached = _cache.get(key)
        # Live values are kept 12 h; a saved-copy fallback only 30 min, so live is retried soon.
        if cached and now - cached[0] < (FALLBACK_CACHE_SECONDS if cached[2] else CACHE_SECONDS):
            return cached[1], cached[2]
    series, saved = None, False
    if not snapshots.offline_mode():
        try:
            series = _fetch_live(key)
        except Exception:
            series = None
    if series is None:
        series, saved = snapshots.load_reference(key), True
    if series is not None:
        with _lock:
            _cache[key] = (now, series, saved)
    return series, saved


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def _as_date(value) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


def risk_free(currency: str | None, start, end) -> dict | None:
    """Average annual risk-free rate (percent) for a currency over [start, end].

    MXN uses CETES and USD the 3-month T-bill. Other currencies return None, and
    the metrics then fall back to 0% (stated in the response).
    """
    key = {"MXN": "rf_MXN", "USD": "rf_USD"}.get((currency or "").upper())
    if not key:
        return None
    series, saved = get_series(key)
    if series is None or series.empty:
        return None
    start_d, end_d = _as_date(start), _as_date(end)
    window = series[(series.index >= pd.Timestamp(start_d.replace(day=1))) & (series.index <= pd.Timestamp(end_d))]
    if window.empty:
        window = series[series.index <= pd.Timestamp(end_d)].tail(1)
    if window.empty:
        return None
    return {
        "currency": currency.upper(),
        "rate_pct": round(float(window.mean()), 4),
        "source": SERIES[key]["label"],
        "through": window.index[-1].date().isoformat(),
        "saved_copy": saved,
    }


def inflation(currency: str | None, start, end) -> dict | None:
    """Cumulative consumer-price inflation (percent) between the months of start and end.

    When the latest published month is before the end date, it measures inflation
    up to that month and says so (``through``).
    """
    key = {"MXN": "cpi_MXN", "USD": "cpi_USD"}.get((currency or "").upper())
    if not key:
        return None
    series, saved = get_series(key)
    if series is None or series.empty:
        return None
    start_m = pd.Timestamp(_as_date(start).replace(day=1))
    end_m = pd.Timestamp(_as_date(end).replace(day=1))
    if start_m < series.index[0]:
        return None
    base = series[series.index <= start_m]
    last = series[series.index <= end_m]
    if base.empty or last.empty or last.index[-1] <= base.index[-1]:
        return None
    return {
        "currency": currency.upper(),
        "inflation_pct": round((float(last.iloc[-1]) / float(base.iloc[-1]) - 1) * 100, 4),
        "from_month": base.index[-1].strftime("%Y-%m"),
        "through_month": last.index[-1].strftime("%Y-%m"),
        "partial": last.index[-1] < end_m,
        "source": SERIES[key]["label"],
        "saved_copy": saved,
    }


def real_return_pct(nominal_pct: float | None, inflation_pct: float | None) -> float | None:
    """Fisher: (1 + nominal) / (1 + inflation) - 1, in percent."""
    if nominal_pct is None or inflation_pct is None:
        return None
    return ((1 + nominal_pct / 100) / (1 + inflation_pct / 100) - 1) * 100
