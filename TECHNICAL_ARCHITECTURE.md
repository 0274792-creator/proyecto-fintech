# Technical Architecture

## Project Purpose

This repository is a Python market-data prototype for Wealthtech use cases. It retrieves historical asset data, cleans and normalizes it, combines the available datasets, and exports CSV/XLS files that can support later financial analysis.

## Current Architecture

```text
Browser: choose up to 5 assets and inclusive date range
        |
        v
Local Python HTTP server: app.py  <--- signed Mercado Pago webhooks (/api/billing/webhook)
        |                                    |
        v                                    v
market_data_download.py              billing.py -> SQLite (quotas, subscriptions)
  -> 15-min in-memory cache
  -> yfinance -> pandas normalization (+ quote currency)
        |                       |                          |
        v                       v                          v
Filtered CSV download   JSON -> table + charts     /informe comparison report
```

The repository also retains the standalone CSV/XLS generation script. SQLite records per-browser monthly CSV quotas and pending/authorized Mercado Pago plans. The integration supports recurring preapproval checkout, and subscription status changes only through signed webhooks; it remains inactive until private credentials and public HTTPS deployment are configured. The local prototype uses an anonymous cookie, not verified account authentication, and is not suitable for production quota enforcement. The repository does not contain a portfolio manager or trade execution system.

## Data Flow

### 1. Asset selection

`market_data_download.py` defines default asset-to-ticker mappings in `ASSET_TICKERS`. The web interface lets a user choose up to five assets, from these defaults or from Yahoo Finance search results, and select the start and end dates. The default mappings include:

- `Nasdaq`: `^IXIC`
- `IPC México`: `^MXX` (Mexican stock index, quoted in MXN)
- `S&P 500`: `^GSPC`
- `GLD`: `GLD`

Symbols outside `ASSET_TICKERS` must match a conservative pattern (`market_catalog.SYMBOL_PATTERN`); free text and multi-symbol strings are rejected.

### 2. Python orchestration

`app.py` serves the dashboard and validates selected assets and dates. The standalone script's `main()` continues to call `download_market_data()` and `export_data()` for batch CSV/XLS generation.

### 3. yfinance retrieval

`fetch_ticker_data()` calls `yfinance.download()` with the selected inclusive date range (converting the end date to yfinance's exclusive bound), unadjusted prices, and actions disabled. For an asset with ticker alternatives, it tries each ticker until usable data is returned. Results are cached in memory for 15 minutes per asset and date range (up to 128 entries), so the table, export, report and benchmark lookups do not re-download the same history. The quote currency of each ticker is read once from Yahoo Finance and added as a `currency` column.

Empty responses and exceptions are handled by continuing to the next alternative. If no data is available for an asset, the workflow reports that condition. If no assets produce data, the workflow raises an error rather than exporting an empty result.

### 4. pandas cleaning and normalization

The shared downloader:

- Converts the returned data into a DataFrame
- Handles a possible pandas `MultiIndex`
- Resets the index
- Renames the date field to `date`
- Converts dates to ISO-formatted strings
- Adds `asset`, `ticker` and `currency` metadata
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

`billing.py` stores monthly CSV-export counts and subscription states in SQLite. The free tier includes five exports per UTC calendar month; paid tiers use the plan limits configured in that module. Export requests are counted atomically only after the market data has been retrieved. Subscription status changes only when Mercado Pago sends a signed webhook. The handler verifies the `x-signature` HMAC, ignores topics other than subscription changes (and preapprovals this deployment did not create) with a 200 so they are not retried, and then reads the preapproval status back from Mercado Pago, because the signature does not cover the status. That read uses the merchant's own access token and has no cost. The checkout return URL never changes a plan; it only reports the status already recorded. A checkout that no webhook has confirmed within 1 hour is marked `expired`, so the visitor can start another. Access tokens and webhook secrets are read from server environment variables and must not be stored in source control.

Anonymous visitors still use the visitor cookie; signed-in users are keyed by their account. A production paid service still needs email verification and password reset, secure deployment, subscription cancellation/management, and validated sandbox and live payment flows before enabling checkout.

### 8b. Accounts and plan checkout

`accounts.py` adds username/password accounts stored in the same SQLite database. Passwords are kept only as salted PBKDF2-SHA256 hashes (600,000 iterations); sessions are random tokens in an HttpOnly, SameSite=Lax cookie, with only a SHA-256 of each token stored. Five failed sign-ins per username and client lock that pair for 15 minutes, and unknown usernames take the same time as wrong passwords. Each account owns a `billing_id` that keys its quota and subscription, so plans follow the account across browsers; on sign-up an unclaimed anonymous visitor id is adopted so earlier usage carries over, and on sign-out the browser receives a fresh anonymous id. All POST endpoints (`/api/auth/signup`, `/api/auth/login`, `/api/auth/logout`, `/api/billing/*`) require a same-origin request.

Plan buttons follow `checkout_mode()`: `mercado_pago` when an access token and public HTTPS URL are configured; `simulated` when they are not and the server is bound to a loopback address (or `MARKETLENS_SIMULATED_CHECKOUT=true`), where `/api/billing/simulate` and `/api/billing/cancel` change the plan with no payment using `sim_`-prefixed subscription records; otherwise `unavailable`. Choosing a plan requires sign-in.

Private beta: when `MARKETLENS_BETA_TOKEN` is set (by `start_beta.sh`, which publishes the app through a Cloudflare quick tunnel), the app is invisible without the invite. A first visit to `/?invite=<token>` sets an HttpOnly cookie and redirects to the same address without the token. Any request without a valid invite or cookie, whatever the method or path, gets no HTTP response at all; the server closes the connection. The Mercado Pago webhook path is exempt only while Mercado Pago is configured.

### 9. Premium returns

For paid plans, the JSON endpoint calculates cumulative and annualized price return by asset, preferring adjusted close when available. Annualization is a historical geometric extrapolation over observed elapsed calendar days, not a forecast. These figures do not represent total portfolio return or investment advice.

### 10. Historical scenarios and chart patterns

Intermedio and Avanzado receive historical overlapping-window return distributions for 21, 63, and 252 trading sessions. The API reports sample-window count, 5th percentile, median, 95th percentile, and fraction of negative windows; results use adjusted close where available. Overlapping windows are dependent and do not estimate the probability of future performance.

The OHLC chart shows the latest 90 price candles. A heuristic examines the latest 80 observations for local extrema and may annotate converging triangles or flat rectangles with fitted boundaries. These annotations are exploratory, unvalidated, and not trade signals. No automated buy/sell recommendations are generated.

### 11. Consolidated historical risk metrics

The evaluation dashboard returns a metric row for every selected asset: cumulative return, calendar-day CAGR, annualized volatility, Sharpe, Sortino, maximum drawdown and longest underwater stretch, Beta/annualized alpha against S&P 500, historical one-day 95% VaR/CVaR, positive-day percentage, and best/worst daily return. Returns use adjusted close when available. Annualization uses 252 sessions; Sharpe, Sortino and Jensen's alpha use excess returns over the period's average risk-free rate for the asset's currency (CETES for MXN, 3-month T-bill for USD, from `reference_data.py`; other currencies use 0%). Beta/alpha require at least 30 common daily returns; otherwise they are `null` and shown as unavailable. When S&P 500 is not selected, the API fetches it for internal benchmark comparison only; it is not added to the requested export or data table. Beta and alpha are omitted, with a `beta_omitted_reason`, for assets quoted in a different currency than the benchmark (for example MXN vs USD).

### 12. Comparison report

`/informe` compares 2–3 assets on their shared trading dates, normalized to a base of 100. It is available to every plan with the same gates as the dashboard: free sees the chart; Basic adds cumulative return and CAGR; Intermediate/Advanced add volatility, maximum drawdown and Sharpe. Each asset shows its quote currency, and a warning appears when currencies differ, because no FX conversion is applied.

These are historical descriptive statistics. Sharpe/Sortino are sensitive to sample and assumptions; VaR does not describe the worst possible loss; drawdown and historical performance do not predict future outcomes. No inflation, taxes, fees, or portfolio weights are modeled.

## Technology Roles

- **Python (standard library `http.server`, `sqlite3`):** Runs the web server, quota/subscription storage, and the end-to-end retrieval, transformation, and export workflow.
- **pandas / numpy:** Represent, clean, combine, sort, and write tabular data; compute metrics.
- **Mercado Pago (signed webhooks):** Drive subscription status; no paid market-data API is used.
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


### 12. v2.2 data services

- `snapshots.py` / `update_snapshots.py`: saved daily history (since 2019) for 13 demo symbols plus reference series, used when the live provider fails or `MARKETLENS_OFFLINE=true`. Responses carry `saved_copy` so the UI can say which assets come from the copy and its date.
- `reference_data.py`: FRED CSV (`INTGSTMXM193N`, `DTB3`) and IMF SDMX JSON (`CPI` for MEX and USA), cached 12 h (30 min after a fallback), with the saved copy as fallback. Provides `risk_free()`, `inflation()` and `real_return_pct()`.
- `fx.py`: `convert_currency()` multiplies OHLC/adjusted prices by the latest daily rate on or before each date (`{SRC}{DST}=X`, or the inverse pair), keeps `original_currency` and `fx_rate`, and leaves volume unchanged.
- `analytics.correlation_matrix()`: Pearson correlation of daily returns on common dates (minimum 20).
- `accounts.py`: `saved_comparisons` table (20 per user), `change_password()` and `delete_account()`; routes `GET/POST /api/saved`, `POST /api/saved/delete`, `POST /api/account/password`, `POST /api/account/delete` (same-origin, signed in).
