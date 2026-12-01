# SPEC.md

## Problem
Retail investors and finance students need access to usable market data, but the process is fragmented across sources and data formats. This project addresses that workflow gap by retrieving historical market data, normalizing it, and exporting it in a clean format that can support later analysis.

## Value proposition
The prototype reduces the work required to turn historical market data into a consistent, reusable dataset. It exports structured data and adds descriptive charts, historical metrics and a comparison report; it does not provide forecasts or recommendations.

## Wealthtech classification
This is a Wealthtech analytics/data prototype because it supports investment research and decision-making without managing, investing, or custodying client assets.

## Current product scope
### IMPLEMENTED
- First screen is the comparison: search box, selected assets, dates and currency above a base-100 chart with one color per asset (S&P 500 and GLD load by default); every new query stays on that chart
- Search of any Yahoo Finance symbol (validated against a conservative pattern) plus configured defaults; up to five assets per comparison
- Historical data retrieval through yfinance, with an in-memory 15-minute cache and a saved offline copy (`snapshots/`) when the provider fails
- Data cleaning, normalization, combination and sorting with pandas; every row carries its quote currency
- Optional conversion of all prices to MXN or USD with daily Yahoo Finance exchange rates
- Charts: base-100 comparison, closing price and OHLC candlesticks with volume
- Analytics by plan: cumulative and annualized returns, inflation-adjusted returns and an "if you had invested" simulator (Basic+); volatility, maximum drawdown, Sharpe/Sortino/alpha over CETES or T-bill, correlation table, historical scenarios and pattern annotations (Intermediate+)
- Printable comparison report for 2–3 assets with the same plan gates
- CSV download with currency column and monthly quotas (5 / 20 / 100 / unlimited)
- Accounts: sign-up and sign-in with username and password (PBKDF2-SHA256, 30-day HttpOnly session, lockout after 5 failed attempts); password rule of 8+ characters with a letter and a number, not containing the username nor a common word; password change and account deletion
- Plans and quotas belong to the account, so they follow the user to any browser; saved comparisons per account
- Privacy notice (`/privacidad`, LFPDPPP 2025 art. 15) and terms and conditions (`/terminos`); a short privacy notice and a required acceptance checkbox at sign-up (art. 16), with the accepted version and date stored on the account
- Prices shown with IVA included (LFPC art. 7 Bis); one disclaimer in the footer of every page
- Mercado Pago recurring preapproval checkout; subscription status changes only through signed webhooks; unconfirmed checkouts expire after 1 hour (pending deployment configuration). Locally, a clearly labelled simulated checkout changes the plan without any charge

### PLANNED
- A licensed market-data provider before charging for exports (Yahoo Finance data cannot be resold)
- Email verification and password reset
- Public deployment with a stable URL

### OUT OF SCOPE
- Asset custody
- Portfolio management
- Trade execution
- Personalized investment advice: recommendations or model portfolios based on a user's profile, and buy/sell alerts (would require registration as an investment adviser with the CNBV, LMV art. 225)

## Target user
- Retail investors who want simple access to market and asset data
- Finance students comparing asset performance
- Analysts reviewing market trends across multiple instruments

## Core flow
1. The user opens the app on the comparison screen, searches for assets (or picks defaults) and chooses dates and a display currency.
2. The app fetches the historical data from Yahoo Finance (free) through yfinance, or from the saved copy if the provider fails.
3. The dataset is cleaned, normalized and, if requested, converted to MXN or USD.
4. The comparison chart, summary, analytics and report are shown according to the user's plan.
5. The user can save the comparison to their account and export the rows to CSV within the plan's monthly quota.

## Technical architecture
The local Python HTTP server serves the web interface and its data endpoints. The interface sends asset and inclusive date filters to `market_data_download.py`, which retrieves market data through yfinance. pandas normalizes the results and returns them to the browser for the table and charts, or exports the filtered rows as CSV. The standalone script also retains CSV and XLS exports through pandas and xlwt. The local interface is a development MVP, not a production deployment.

## Inputs
The current interface accepts up to five assets and a date range. Default ticker mappings are configured in `ASSET_TICKERS`, `^GSPC` (S&P 500), `^IXIC` (Nasdaq), `^MXX` (IPC México) and `GLD`. The earlier Solera default (`SLH`/`SLERA`) was removed after Yahoo Finance stopped returning data for both tickers. Other symbols come from the Yahoo Finance search and must match a conservative symbol pattern.

## Processing
The script handles ticker alternatives, exceptions, empty responses, possible MultiIndex columns, date conversion, metadata assignment (asset, ticker and quote currency), concatenation, sorting, and column-name normalization. The ticker column is kept so each row identifies its instrument.

## Outputs
The web MVP downloads the selected historical rows as CSV. The standalone script continues to write `market_data_exports/market_data_clean.csv` and `market_data_exports/market_data_clean.xls` for downstream analysis.

## Data model explained in plain language
Each row in the exported dataset represents one trading day for one asset. A row contains the date, the asset label, the ticker, the quote currency, the daily price points (open, high, low, close), and the trading volume. This makes it easy to compare how different assets evolved over time in a single table.

## Monetization model
Monthly subscriptions with IVA included: Básico MXN 249, Intermedio MXN 499, Avanzado MXN 999 (net of IVA: 214.66, 430.17, 861.21). Users come from three channels modelled month by month (paid social, content/SEO, university alliances), convert from free sign-up to a paid plan at 6% and cancel at 6% a month. All figures, sources and unit economics are in `modelo/MarketLens_Modelo_Financiero.xlsx`; see AGENTS.md for the summary.

## Closed dependency list
The project currently depends on the following libraries:
- pandas
- numpy
- yfinance
- xlwt
- openpyxl

Versions are pinned in `market_data_exports/requirements.txt`. The web server (`http.server`) and database (`sqlite3`) come from the Python standard library. No paid market-data API is used. `openpyxl` is listed but is not directly imported by the current script; the executed XLS export uses `xlwt`.

## Current limitations
The MVP currently uses an anonymous browser cookie rather than verified user accounts. Its proposed tiers are: free (5 CSV downloads/month), Basic (MXN 249/month, 20 downloads), Intermediate (MXN 499/month, 100 downloads), and Advanced (MXN 999/month, unlimited downloads). Paid tiers unlock cumulative and annualized historical return calculations. Mercado Pago checkout code is present but disabled unless access token, webhook secret, and a public HTTPS base URL are configured. Only CSV exports count toward the quota; the on-screen table is not metered. Yahoo Finance data is not licensed for commercial redistribution. The local prototype cannot reliably prevent quota circumvention and is not ready to process production subscriptions until authentication, cancellation management, deployment security, commercial approval, and sandbox/production payment testing are complete. The chart and metrics are historical information, not investment recommendations.

## Future product direction
A later version could add verified accounts, a licensed data source, FX-converted comparisons, and richer reporting while preserving the current retrieval and export workflow. These are planned directions, not current capabilities.
