"""Convert historical prices to a common currency (MXN or USD).

Exchange rates are Yahoo Finance daily closes for the pair (for example
``USDMXN=X``, pesos per dollar), taken through the same cached download path
as prices, so they also fall back to the saved copy offline. Each price is
multiplied by the latest rate available on or before its date. Volume is not
converted. The original currency and the rate used are kept as columns, so the
CSV export stays auditable.
"""

from __future__ import annotations

import pandas as pd

import market_data_download

SUPPORTED_CURRENCIES = ("MXN", "USD")
PRICE_COLUMNS = ("open", "high", "low", "close", "adj_close")


def parse_currency(value: str | None) -> str | None:
    """'' or 'original' → None (no conversion); MXN/USD → that code."""
    code = (value or "").strip().upper()
    if code in {"", "ORIGINAL"}:
        return None
    if code not in SUPPORTED_CURRENCIES:
        raise ValueError("Elige ver los precios en su moneda original, en MXN o en USD.")
    return code


def _rate_frame(pair: str, start: str, end: str | None):
    frame = market_data_download.fetch_ticker_data(f"FX {pair}", [f"{pair}=X"], start, end)
    if frame is None or frame.empty or "close" not in frame.columns:
        return None
    rates = pd.Series(pd.to_numeric(frame["close"], errors="coerce").values,
                      index=pd.to_datetime(frame["date"])).dropna()
    rates = rates[rates > 0]
    return (rates.sort_index(), bool(frame.attrs.get("saved_copy"))) if not rates.empty else None


def exchange_rates(source: str, target: str, start: str, end: str | None):
    """Daily rate to multiply `source` prices by to get `target` prices, and whether
    it came from the saved copy. Tries the direct pair, then the inverse pair."""
    # Start a week early so the first trading days have a prior rate.
    early = (pd.Timestamp(start) - pd.Timedelta(days=7)).date().isoformat()
    direct = _rate_frame(f"{source}{target}", early, end)
    if direct is not None:
        return direct
    inverse = _rate_frame(f"{target}{source}", early, end)
    if inverse is not None:
        return 1 / inverse[0], inverse[1]
    return None


def convert_currency(data: pd.DataFrame, target: str | None, start: str, end: str | None):
    """Return (converted data, notes). Assets already in `target` are left as they are."""
    if not target or data.empty:
        return data, []
    frames, notes = [], []
    saved_copy_assets = list(data.attrs.get("saved_copy_assets", []))
    for asset, rows in data.groupby("asset", sort=False):
        rows = rows.copy()
        known = rows["currency"].dropna().astype(str).str.upper() if "currency" in rows else pd.Series(dtype=str)
        source = known.iloc[0] if not known.empty else None
        if source == target:
            frames.append(rows)
            continue
        if source is None:
            notes.append({"asset": asset, "status": "unknown_currency",
                          "message": f"{asset}: moneda desconocida, se muestra sin convertir."})
            frames.append(rows)
            continue
        found = exchange_rates(source, target, start, end)
        if found is None:
            notes.append({"asset": asset, "status": "no_rate",
                          "message": f"{asset}: no hay tipo de cambio {source}/{target}; se muestra en {source}."})
            frames.append(rows)
            continue
        rates, from_saved = found
        dates = pd.to_datetime(rows["date"])
        applied = rates.reindex(rates.index.union(dates)).ffill().bfill().reindex(dates).to_numpy()
        for column in PRICE_COLUMNS:
            if column in rows.columns:
                rows[column] = pd.to_numeric(rows[column], errors="coerce") * applied
        rows["original_currency"] = source
        rows["fx_rate"] = applied
        rows["currency"] = target
        if from_saved and asset not in saved_copy_assets:
            saved_copy_assets.append(asset)
        notes.append({"asset": asset, "status": "converted", "from": source, "to": target,
                      "message": f"{asset}: convertido de {source} a {target} con el tipo de cambio diario {source}/{target}."})
        frames.append(rows)
    converted = pd.concat(frames, ignore_index=True).sort_values(["asset", "date"]).reset_index(drop=True)
    converted.attrs["saved_copy_assets"] = sorted(set(saved_copy_assets))
    return converted, notes
