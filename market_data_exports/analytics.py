"""Descriptive technical-analysis annotations and historical scenarios.

These calculations summarize historical observations. They are not forecasts,
trade recommendations, or indicators of future performance.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd


def _ohlc_series(data: pd.DataFrame) -> pd.DataFrame:
    columns = {column: pd.to_numeric(data[column], errors="coerce") for column in ("open", "high", "low", "close") if column in data.columns}
    if not {"open", "high", "low", "close"}.issubset(columns):
        return pd.DataFrame()
    result = pd.DataFrame(columns)
    result["date"] = pd.to_datetime(data["date"], errors="coerce").values
    result = result.dropna().sort_values("date").reset_index(drop=True)
    return result


def _pivots(values: np.ndarray, window: int = 2) -> tuple[list[int], list[int]]:
    highs: list[int] = []
    lows: list[int] = []
    for index in range(window, len(values) - window):
        neighborhood = values[index - window:index + window + 1]
        if values[index] == neighborhood.max() and np.count_nonzero(neighborhood == values[index]) == 1:
            highs.append(index)
        if values[index] == neighborhood.min() and np.count_nonzero(neighborhood == values[index]) == 1:
            lows.append(index)
    return highs, lows


def detect_chart_patterns(data: pd.DataFrame) -> list[dict[str, Any]]:
    """Detect coarse converging-triangle or flat-rectangle structures in recent OHLC."""
    points = _ohlc_series(data).tail(80).reset_index(drop=True)
    if len(points) < 20:
        return []
    high_indices, _ = _pivots(points["high"].to_numpy())
    _, low_indices = _pivots(points["low"].to_numpy())
    if len(high_indices) < 2 or len(low_indices) < 2:
        return []
    # Use the last three confirmed pivots on each side to avoid old chart regimes.
    high_indices = high_indices[-3:]
    low_indices = low_indices[-3:]
    x_high = np.asarray(high_indices, dtype=float)
    x_low = np.asarray(low_indices, dtype=float)
    y_high = points.loc[high_indices, "high"].to_numpy(dtype=float)
    y_low = points.loc[low_indices, "low"].to_numpy(dtype=float)
    high_slope = float(np.polyfit(x_high, y_high, 1)[0])
    low_slope = float(np.polyfit(x_low, y_low, 1)[0])
    scale = float(points["close"].median())
    if scale <= 0:
        return []

    upper_now = float(np.polyval(np.polyfit(x_high, y_high, 1), len(points) - 1))
    lower_now = float(np.polyval(np.polyfit(x_low, y_low, 1), len(points) - 1))
    upper_start = float(np.polyval(np.polyfit(x_high, y_high, 1), 0))
    lower_start = float(np.polyval(np.polyfit(x_low, y_low, 1), 0))
    spread_now = upper_now - lower_now
    spread_start = upper_start - lower_start
    if spread_now <= 0 or spread_start <= 0:
        return []

    flat_tolerance = 0.0008 * scale
    contracting = spread_now < spread_start * 0.8
    if abs(high_slope) <= flat_tolerance and abs(low_slope) <= flat_tolerance:
        pattern_type = "Rectángulo"
    elif contracting and high_slope < -flat_tolerance and low_slope > flat_tolerance:
        pattern_type = "Triángulo simétrico"
    elif contracting and abs(high_slope) <= flat_tolerance and low_slope > flat_tolerance:
        pattern_type = "Triángulo ascendente"
    elif contracting and high_slope < -flat_tolerance and abs(low_slope) <= flat_tolerance:
        pattern_type = "Triángulo descendente"
    else:
        return []

    last_close = float(points.iloc[-1]["close"])
    if last_close > upper_now * 1.005:
        status = "Precio por encima del límite estimado"
    elif last_close < lower_now * 0.995:
        status = "Precio por debajo del límite estimado"
    else:
        status = "Rango de líneas todavía sin ruptura confirmada"
    return [
        {
            "pattern": pattern_type,
            "status": status,
            "start_date": points.iloc[0]["date"].date().isoformat(),
            "end_date": points.iloc[-1]["date"].date().isoformat(),
            "upper_start": upper_start,
            "lower_start": lower_start,
            "upper_boundary": upper_now,
            "lower_boundary": lower_now,
            "evidence": f"Estructura heurística sobre {len(points)} sesiones y {len(high_indices)} máximos/{len(low_indices)} mínimos locales.",
            "confidence": "No validada; requiere revisión visual.",
        }
    ]


def historical_scenarios(data: pd.DataFrame) -> list[dict[str, Any]]:
    """Return empirical historical outcome quantiles for three trading horizons."""
    results: list[dict[str, Any]] = []
    for asset, asset_data in data.groupby("asset"):
        # Windows are meaningful only in chronological order.
        if "date" in asset_data.columns:
            asset_data = asset_data.assign(
                _parsed_date=pd.to_datetime(asset_data["date"], errors="coerce")
            ).dropna(subset=["_parsed_date"]).sort_values("_parsed_date")
            asset_data = asset_data.drop_duplicates("_parsed_date", keep="last")
        price_column = "adj_close" if "adj_close" in asset_data.columns else "close"
        prices = pd.to_numeric(asset_data[price_column], errors="coerce")
        prices = prices[np.isfinite(prices) & (prices > 0)].to_numpy(dtype=float)
        if len(prices) < 3:
            continue
        for horizon, label in ((21, "21 sesiones"), (63, "63 sesiones"), (252, "252 sesiones")):
            if len(prices) <= horizon:
                continue
            horizon_returns = prices[horizon:] / prices[:-horizon] - 1
            horizon_returns = horizon_returns[np.isfinite(horizon_returns)]
            if len(horizon_returns) == 0:
                continue
            q05, q50, q95 = np.quantile(horizon_returns, [0.05, 0.50, 0.95])
            results.append(
                {
                    "asset": asset,
                    "horizon_sessions": horizon,
                    "horizon_label": label,
                    "historical_windows": int(len(horizon_returns)),
                    "negative_window_pct": float(np.mean(horizon_returns < 0) * 100),
                    "q05_return_pct": float(q05 * 100),
                    "median_return_pct": float(q50 * 100),
                    "q95_return_pct": float(q95 * 100),
                    "calculated_at": date.today().isoformat(),
                    "method": "Cuantiles empíricos de ventanas históricas solapadas",
                    "price_basis": "adj_close" if price_column == "adj_close" else "close",
                }
            )
    return results


def comprehensive_risk_metrics(
    data: pd.DataFrame,
    benchmark_asset: str = "S&P 500",
    minimum_beta_observations: int = 30,
    risk_free_rates: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Calculate descriptive historical performance/risk statistics by asset.

    Daily returns prefer adjusted close. Beta and alpha are emitted only when
    at least ``minimum_beta_observations`` are aligned with the benchmark.
    ``risk_free_rates`` maps a quote currency to an annual risk-free rate in
    percent (e.g. {"MXN": 6.6, "USD": 3.7}); Sharpe, Sortino and alpha use the
    excess return over that rate. Currencies without a rate use 0%.
    """
    if "asset" not in data.columns or "date" not in data.columns:
        return []

    price_column = "adj_close" if "adj_close" in data.columns else "close"
    if price_column not in data.columns:
        return []

    # Quote currency per asset, when known. Beta/alpha against a benchmark quoted
    # in another currency would mix FX moves into the estimate, so it is omitted.
    currency_by_asset: dict[str, str] = {}
    if "currency" in data.columns:
        for asset_name, values in data.groupby("asset")["currency"]:
            known = values.dropna().astype(str).str.strip().str.upper()
            known = known[known != ""]
            if not known.empty:
                currency_by_asset[asset_name] = known.iloc[0]
    benchmark_currency = currency_by_asset.get(benchmark_asset)

    prepared = data[["asset", "date", price_column]].copy()
    prepared["date"] = pd.to_datetime(prepared["date"], errors="coerce")
    prepared[price_column] = pd.to_numeric(prepared[price_column], errors="coerce")
    prepared = prepared.dropna(subset=["asset", "date", price_column])
    prepared = prepared[prepared[price_column] > 0]
    prepared = prepared.sort_values("date").drop_duplicates(["asset", "date"], keep="last")

    benchmark = prepared[prepared["asset"] == benchmark_asset].set_index("date")[price_column].pct_change().dropna()
    results: list[dict[str, Any]] = []
    for asset, asset_data in prepared.groupby("asset"):
        asset_data = asset_data.sort_values("date")
        prices = asset_data.set_index("date")[price_column]
        daily_returns = prices.pct_change().dropna()
        if len(prices) < 2 or daily_returns.empty:
            continue

        first_date = prices.index[0]
        last_date = prices.index[-1]
        elapsed_days = (last_date - first_date).days
        first_price = float(prices.iloc[0])
        last_price = float(prices.iloc[-1])
        cumulative_return = (last_price / first_price) - 1
        cagr = (last_price / first_price) ** (365.25 / elapsed_days) - 1 if elapsed_days > 0 else np.nan

        asset_currency = currency_by_asset.get(asset)
        rf_annual_pct = (risk_free_rates or {}).get(asset_currency) if asset_currency else None
        rf_daily = (1 + rf_annual_pct / 100) ** (1 / 252) - 1 if rf_annual_pct is not None else 0.0
        excess_returns = daily_returns - rf_daily
        daily_std = float(daily_returns.std(ddof=1)) if len(daily_returns) >= 2 else np.nan
        annualized_volatility = daily_std * np.sqrt(252) if np.isfinite(daily_std) else np.nan
        sharpe = (
            float(excess_returns.mean()) / daily_std * np.sqrt(252)
            if np.isfinite(daily_std) and daily_std > 0
            else np.nan
        )
        downside_deviation = float(np.sqrt(np.square(np.minimum(excess_returns, 0)).mean()))
        sortino = (
            float(excess_returns.mean()) / downside_deviation * np.sqrt(252)
            if np.isfinite(downside_deviation) and downside_deviation > 0
            else np.nan
        )

        growth = (1 + daily_returns).cumprod()
        wealth = pd.Series(np.concatenate(([1.0], growth.to_numpy(dtype=float))))
        drawdown = wealth / wealth.cummax() - 1
        max_drawdown = float(drawdown.min())
        drawdown_duration = 0
        longest_drawdown_duration = 0
        for underwater in drawdown < 0:
            drawdown_duration = drawdown_duration + 1 if underwater else 0
            longest_drawdown_duration = max(longest_drawdown_duration, drawdown_duration)

        var_threshold = float(daily_returns.quantile(0.05))
        tail_returns = daily_returns[daily_returns <= var_threshold]
        matched = pd.concat(
            [daily_returns.rename("asset"), benchmark.rename("benchmark")],
            axis=1,
            join="inner",
        ).dropna()
        beta: float | None = None
        alpha_annualized: float | None = None
        benchmark_count = len(matched)
        currency_mismatch = bool(
            asset_currency and benchmark_currency and asset_currency != benchmark_currency
        )
        if (
            asset != benchmark_asset
            and not currency_mismatch
            and benchmark_count >= minimum_beta_observations
            and float(matched["benchmark"].var(ddof=1)) > 0
        ):
            beta_value = float(matched["asset"].cov(matched["benchmark"]) / matched["benchmark"].var(ddof=1))
            # Jensen's alpha on excess returns (asset and benchmark share a currency here).
            alpha_value = ((float(matched["asset"].mean()) - rf_daily)
                           - beta_value * (float(matched["benchmark"].mean()) - rf_daily)) * 252
            if np.isfinite(beta_value) and np.isfinite(alpha_value):
                beta = beta_value
                alpha_annualized = alpha_value * 100

        def percent_or_none(value: float) -> float | None:
            return float(value * 100) if np.isfinite(value) else None

        def scalar_or_none(value: float) -> float | None:
            return float(value) if np.isfinite(value) else None

        results.append(
            {
                "asset": asset,
                "currency": asset_currency,
                "beta_omitted_reason": (
                    f"Moneda distinta al índice de referencia ({asset_currency} vs {benchmark_currency})"
                    if currency_mismatch and asset != benchmark_asset else None
                ),
                "start_date": first_date.date().isoformat(),
                "end_date": last_date.date().isoformat(),
                "price_basis": price_column,
                "observations": int(len(prices)),
                "daily_return_observations": int(len(daily_returns)),
                "cumulative_return_pct": percent_or_none(cumulative_return),
                "cagr_pct": percent_or_none(cagr),
                "annualized_volatility_pct": percent_or_none(annualized_volatility),
                "sharpe_ratio": scalar_or_none(sharpe),
                "sortino_ratio": scalar_or_none(sortino),
                "risk_free_rate_pct": rf_annual_pct if rf_annual_pct is not None else 0.0,
                "max_drawdown_pct": percent_or_none(max_drawdown),
                "longest_drawdown_sessions": int(longest_drawdown_duration),
                "beta_vs_benchmark": scalar_or_none(beta) if beta is not None else None,
                "alpha_annualized_pct": scalar_or_none(alpha_annualized) if alpha_annualized is not None else None,
                "benchmark_asset": benchmark_asset if asset != benchmark_asset else None,
                "benchmark_observations": int(benchmark_count) if asset != benchmark_asset else None,
                "historical_var_95_1d_pct": percent_or_none(max(0.0, -var_threshold)),
                "historical_cvar_95_1d_pct": percent_or_none(max(0.0, -float(tail_returns.mean()))),
                "positive_days_pct": percent_or_none(float((daily_returns > 0).mean())),
                "best_day_pct": percent_or_none(float(daily_returns.max())),
                "worst_day_pct": percent_or_none(float(daily_returns.min())),
                "assumptions": {
                    "annualization_sessions": 252,
                    "risk_free_rate": (f"{rf_annual_pct:.2f}% anual ({asset_currency})"
                                       if rf_annual_pct is not None else "0% (sin tasa de referencia para esta moneda)"),
                    "var_method": "Histórico, cola inferior de retornos diarios (95%)",
                    "beta_minimum_aligned_sessions": minimum_beta_observations,
                },
            }
        )
    return results


def correlation_matrix(data: pd.DataFrame, minimum_observations: int = 20) -> dict[str, Any] | None:
    """Correlation of daily returns between the assets, on their common dates.

    +1 means they moved together, 0 unrelated, -1 opposite. Needs at least two
    assets and ``minimum_observations`` shared daily returns.
    """
    if "asset" not in data.columns or "date" not in data.columns:
        return None
    price_column = "adj_close" if "adj_close" in data.columns else "close"
    prices = data.assign(**{price_column: pd.to_numeric(data[price_column], errors="coerce")})
    prices = prices.pivot_table(index="date", columns="asset", values=price_column, aggfunc="last")
    if prices.shape[1] < 2:
        return None
    returns = prices.sort_index().pct_change().dropna(how="any")
    if len(returns) < minimum_observations:
        return None
    matrix = returns.corr()
    assets = list(matrix.columns)
    return {
        "assets": assets,
        "matrix": [[round(float(matrix.loc[row, column]), 4) for column in assets] for row in assets],
        "observations": int(len(returns)),
    }
