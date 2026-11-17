# Technical Architecture

## Project Purpose

This repository is a Python market-data prototype for Wealthtech use cases. It retrieves historical asset data, cleans and normalizes it, combines the available datasets, and exports CSV/XLS files that can support later financial analysis.

## Current Architecture

```text
Browser: choose assets and inclusive date range
        |
        v
Local Python HTTP server: app.py
        |
        v
market_data_download.py -> yfinance -> pandas normalization
        |                                      |
        v                                      v
Filtered CSV download                 JSON -> price table + close chart
```

The repository also retains the standalone CSV/XLS generation script. SQLite records per-browser monthly CSV quotas and pending/authorized Mercado Pago plans. The integration supports recurring preapproval, status verification, and signed webhooks but remains inactive until private credentials and public HTTPS deployment are configured. The local prototype uses an anonymous cookie, not verified account authentication, and is not suitable for production quota enforcement. The repository does not contain a portfolio manager or trade execution system.

## Data Flow

### 1. ASSET_TICKERS configuration

`market_data_download.py` defines the available asset-to-ticker configuration in `ASSET_TICKERS`. The web interface lets a user choose which configured assets to query and select the start and end dates. The mappings include:

- `Solera`: `SLH`, with `SLERA` as a fallback ticker
- `S&P 500`: `^GSPC`
- `GLD`: `GLD`

The interface supports selecting configured assets, but it does not accept arbitrary ticker symbols from the user.

### 2. Python orchestration

`app.py` serves the dashboard and validates selected assets and dates. The standalone script's `main()` continues to call `download_market_data()` and `export_data()` for batch CSV/XLS generation.

### 3. yfinance retrieval

`fetch_ticker_data()` calls `yfinance.download()` with the selected inclusive date range (converting the end date to yfinance's exclusive bound), unadjusted prices, and actions disabled. For an asset with ticker alternatives, it tries each ticker until usable data is returned.

Empty responses and exceptions are handled by continuing to the next alternative. If no data is available for an asset, the workflow reports that condition. If no assets produce data, the workflow raises an error rather than exporting an empty result.

### 4. pandas cleaning and normalization

The shared downloader:

- Converts the returned data into a DataFrame
- Handles a possible pandas `MultiIndex`
- Resets the index
- Renames the date field to `date`
- Converts dates to ISO-formatted strings
- Adds `asset` and `ticker` metadata
- Combines successful asset DataFrames with `pd.concat`
- Sorts the combined data by `asset` and `date`
- Normalizes price fields to lowercase, underscore-separated names
- Preserves `asset` and `ticker` in the long-form result so the export identifies each instrument

### 5. CSV export

The web endpoint exports the filtered result as UTF-8 CSV. The standalone `export_data()` also writes `market_data_clean.csv` through pandas with no index column.

### 6. Browser data view

The JSON endpoint supplies the same normalized result to the browser. The interface renders up to 100 recent rows and a simple closing-price chart; CSV export includes the full requested result.

### 7. XLS export

`export_to_xls()` creates a workbook with `xlwt`, adds a `MarketData` sheet, writes headers and rows, converts missing values to blank cells, and saves `market_data_clean.xls`.

### 8. Subscription and quota

`billing.py` stores monthly CSV-export counts and subscription states in SQLite. The free tier includes five exports per UTC calendar month; paid tiers use the plan limits configured in that module. Export requests are counted atomically only after the market data has been retrieved. Paid access is based on a Mercado Pago preapproval verified by querying Mercado Pago; signed webhook notifications trigger a fresh provider-side status check. Access tokens and webhook secrets are read from server environment variables and must not be stored in source control.

The visitor cookie is an MVP-only identifier. A production paid service needs authenticated identities, secure deployment, subscription cancellation/management, and validated sandbox and live payment flows before enabling checkout.

### 9. Premium returns

For paid plans, the JSON endpoint calculates cumulative and annualized price return by asset, preferring adjusted close when available. Annualization is a historical geometric extrapolation over observed elapsed calendar days, not a forecast. These figures do not represent total portfolio return or investment advice.

### 10. Historical scenarios and chart patterns

Intermedio and Avanzado receive historical overlapping-window return distributions for 21, 63, and 252 trading sessions. The API reports sample-window count, 5th percentile, median, 95th percentile, and fraction of negative windows; results use adjusted close where available. Overlapping windows are dependent and do not estimate the probability of future performance.

The OHLC chart shows the latest 90 price candles. A heuristic examines the latest 80 observations for local extrema and may annotate converging triangles or flat rectangles with fitted boundaries. These annotations are exploratory, unvalidated, and not trade signals. No automated buy/sell recommendations are generated.

## Technology Roles
### 11. Consolidated historical risk metrics

The evaluation dashboard returns a metric row for every selected asset: cumulative return, calendar-day CAGR, annualized volatility, Sharpe, Sortino, maximum drawdown and longest underwater stretch, Beta/annualized alpha against S&P 500, historical one-day 95% VaR/CVaR, positive-day percentage, and best/worst daily return. Returns use adjusted close when available. Annualization uses 252 sessions; risk-free return is assumed to be zero. Beta/alpha require at least 30 common daily returns; otherwise they are `null` and shown as unavailable. When S&P 500 is not selected, the API fetches it for internal benchmark comparison only; it is not added to the requested export or data table.

These are historical descriptive statistics. Sharpe/Sortino are sensitive to sample and assumptions; VaR does not describe the worst possible loss; drawdown and historical performance do not predict future outcomes. No inflation, taxes, fees, or portfolio weights are modeled.

## Technology Roles

- **Python:** Runs the end-to-end retrieval, transformation, and export workflow.
- **pandas:** Represents, cleans, combines, sorts, and writes tabular data.
- **yfinance:** Retrieves historical market data from Yahoo Finance through the library interface.
- **xlwt:** Creates the XLS output file.
- **openpyxl:** Listed in `market_data_exports/requirements.txt`, but not directly imported by the current `market_data_download.py` script. It is not part of the currently executed export path documented above.

## Repository Evidence

- Source implementation: `market_data_exports/market_data_download.py`
- CSV output: `market_data_exports/market_data_clean.csv`
- XLS output: `market_data_exports/market_data_clean.xls`
- Dependency list: `market_data_exports/requirements.txt`

## Boundary

The evaluation MVP exposes a consolidated table of historical performance/risk statistics alongside OHLC candles, heuristic chart annotations and empirical historical scenarios. It does not provide predictive recommendations, portfolio management, custody, execution, or verified user accounts.
