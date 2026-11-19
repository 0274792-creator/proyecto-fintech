"""Refresh the saved copy of market and reference data used when offline.

Usage (from market_data_exports/, with the project's Python):
    python update_snapshots.py

Downloads daily history since 2019 for the tickers in snapshots.DEMO_TICKERS
(Yahoo Finance) and the reference series in reference_data.SERIES (FRED and
IMF), and writes them to snapshots/. Run it before a presentation so the
offline copy is recent.
"""

from __future__ import annotations

import json
from datetime import date

import market_data_download
import reference_data
import snapshots

START = "2019-01-01"


def main() -> None:
    snapshots.MARKET_DIR.mkdir(parents=True, exist_ok=True)
    saved = {}
    for ticker, name in snapshots.DEMO_TICKERS.items():
        frame = market_data_download._fetch_live(name, [ticker], START, None)
        if frame is None or frame.empty:
            print(f"  skipped {ticker}: no data from Yahoo Finance")
            continue
        frame = frame.drop(columns=["asset", "ticker"], errors="ignore")
        frame.to_csv(snapshots.ticker_file(ticker), index=False, float_format="%.6g")
        saved[ticker] = {"name": name, "rows": len(frame), "last": frame["date"].iloc[-1],
                         "currency": frame["currency"].iloc[0]}
        print(f"  {ticker}: {len(frame)} rows to {frame['date'].iloc[-1]}")
    references = {}
    for key in reference_data.SERIES:
        try:
            series = reference_data._fetch_live(key)
        except Exception as exc:  # keep the previous saved copy
            print(f"  skipped {key}: {exc}")
            continue
        snapshots.save_reference(key, series)
        references[key] = {"rows": len(series), "last": series.index[-1].date().isoformat()}
        print(f"  {key}: {len(series)} values to {series.index[-1].date()}")
    snapshots.MANIFEST_PATH.write_text(json.dumps(
        {"updated": date.today().isoformat(), "market": saved, "reference": references},
        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved copy updated in {snapshots.SNAPSHOT_DIR}")


if __name__ == "__main__":
    main()
