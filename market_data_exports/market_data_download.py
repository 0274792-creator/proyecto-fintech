from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import threading
import time

import pandas as pd
import xlwt
import yfinance as yf

from market_catalog import valid_symbol
import snapshots

ASSET_TICKERS = {
    "S&P 500": ["^GSPC"],
    "Nasdaq": ["^IXIC"],
    "IPC México": ["^MXX"],
    "GLD": ["GLD"],
}

OUTPUT_DIR = Path(__file__).resolve().parent
CSV_PATH = OUTPUT_DIR / "market_data_clean.csv"
XLS_PATH = OUTPUT_DIR / "market_data_clean.xls"

# In-memory cache so repeated queries (table, export, report, benchmark) do not
# re-download the same history from Yahoo Finance. Free, per-process only.
CACHE_SECONDS = 15 * 60
CACHE_MAX_ENTRIES = 128
_cache: dict[tuple, tuple[float, pd.DataFrame | None]] = {}
_cache_lock = threading.Lock()


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()
    ticker_currency.cache_clear()
    snapshots.clear_cache()


@lru_cache(maxsize=256)
def ticker_currency(ticker: str) -> str | None:
    """Quote currency reported by Yahoo Finance (e.g. USD, MXN); None if unknown."""
    try:
        currency = yf.Ticker(ticker).fast_info["currency"]
    except Exception:
        return None
    return str(currency).upper() if currency else None


def fetch_ticker_data(
    asset_name: str,
    tickers: list[str],
    start_date: str = "2000-01-01",
    end_date: str | None = None,
):
    key = (asset_name, tuple(tickers), start_date, end_date)
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(key)
        if cached and now - cached[0] < CACHE_SECONDS:
            return None if cached[1] is None else cached[1].copy()
    result = _fetch_ticker_data_uncached(asset_name, tickers, start_date, end_date)
    with _cache_lock:
        if len(_cache) >= CACHE_MAX_ENTRIES:
            oldest = min(_cache, key=lambda item: _cache[item][0])
            _cache.pop(oldest, None)
        _cache[key] = (now, None if result is None else result.copy())
    return result


def _fetch_ticker_data_uncached(
    asset_name: str,
    tickers: list[str],
    start_date: str,
    end_date: str | None,
):
    """Live Yahoo Finance first; the saved copy when offline or when Yahoo fails."""
    if not snapshots.offline_mode():
        live = _fetch_live(asset_name, tickers, start_date, end_date)
        if live is not None:
            return live
    return _from_snapshot(asset_name, tickers, start_date, end_date)


def _from_snapshot(asset_name: str, tickers: list[str], start_date: str, end_date: str | None):
    for ticker in tickers:
        rows = snapshots.load_ticker(ticker, start_date, end_date)
        if rows is None:
            continue
        rows["asset"] = asset_name
        rows["ticker"] = ticker
        leading = ["date", "asset", "ticker", "currency"]
        frame = rows[[*leading, *[column for column in rows.columns if column not in leading]]].reset_index(drop=True)
        frame.attrs["saved_copy"] = True
        return frame
    return None


def _fetch_live(
    asset_name: str,
    tickers: list[str],
    start_date: str,
    end_date: str | None,
):
    for ticker in tickers:
        try:
            df = yf.download(
                ticker,
                start=start_date,
                end=end_date,
                auto_adjust=False,
                actions=False,
                progress=False,
                threads=True,
                ignore_tz=True,
            )
        except Exception:
            continue

        if df is None or df.empty:
            continue

        if isinstance(df.columns, pd.MultiIndex):
            ticker_level = next(
                (level for level in range(df.columns.nlevels)
                 if ticker in df.columns.get_level_values(level)),
                None,
            )
            if ticker_level is not None:
                df = df.xs(ticker, axis=1, level=ticker_level, drop_level=True)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
        df = df.copy()

        df = df.reset_index()
        if "Date" in df.columns:
            df = df.rename(columns={"Date": "date"})
        elif "index" in df.columns:
            df = df.rename(columns={"index": "date"})

        if "date" not in df.columns:
            continue

        df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
        df.columns = [
            str(column).strip().lower().replace(" ", "_") for column in df.columns
        ]
        df["asset"] = asset_name
        df["ticker"] = ticker
        df["currency"] = ticker_currency(ticker)
        leading = ["date", "asset", "ticker", "currency"]
        return df[[*leading, *[column for column in df.columns if column not in leading]]]

    return None


def download_market_data(
    asset_names: list[str] | None = None,
    start_date: str = "2000-01-01",
    end_date: str | None = None,
):
    frames = []
    selected_assets = asset_names or list(ASSET_TICKERS)
    unknown_assets = {asset for asset in selected_assets
                      if asset not in ASSET_TICKERS and not valid_symbol(asset)}
    if unknown_assets:
        raise ValueError(f"Unknown assets: {', '.join(sorted(unknown_assets))}")

    for asset_name in selected_assets:
        tickers = ASSET_TICKERS.get(asset_name, [asset_name.upper()])
        df = fetch_ticker_data(asset_name, tickers, start_date, end_date)
        if df is not None:
            frames.append(df)
        else:
            print(f"No historical data available for {asset_name} from Yahoo Finance.")

    if not frames:
        message = "No hay datos históricos disponibles para los activos y fechas elegidos."
        if snapshots.offline_mode():
            message += (" Sin conexión solo están disponibles: "
                        + ", ".join(symbol for symbol in snapshots.DEMO_TICKERS if not symbol.endswith("=X")) + ".")
        raise ValueError(message)

    saved_copy = sorted({frame["asset"].iloc[0] for frame in frames if frame.attrs.get("saved_copy")})
    combined = pd.concat(frames, ignore_index=True)
    combined = combined.sort_values(["asset", "date"]).reset_index(drop=True)
    # Assets served from the saved copy (offline or provider failure), for the UI notice.
    combined.attrs["saved_copy_assets"] = saved_copy
    return combined


def export_to_xls(dataframe: pd.DataFrame):
    workbook = xlwt.Workbook()
    sheet = workbook.add_sheet("MarketData")

    headers = list(dataframe.columns)
    for col_idx, header in enumerate(headers):
        sheet.write(0, col_idx, header)

    for row_idx, row in enumerate(dataframe.itertuples(index=False), start=1):
        for col_idx, value in enumerate(row):
            if pd.isna(value):
                sheet.write(row_idx, col_idx, "")
            else:
                sheet.write(row_idx, col_idx, value)

    workbook.save(str(XLS_PATH))


def export_data(cleaned_df: pd.DataFrame):
    cleaned_df.to_csv(CSV_PATH, index=False)
    export_to_xls(cleaned_df)
    print(f"Saved clean CSV to: {CSV_PATH}")
    print(f"Saved Excel file to: {XLS_PATH}")


def main():
    data = download_market_data()
    export_data(data)


if __name__ == "__main__":
    main()
