# SPEC.md

## Problem
Retail investors and finance students need access to usable market data, but the process is fragmented across sources and data formats. This project addresses that workflow gap by retrieving historical market data, normalizing it, and exporting it in a clean format that can support later analysis.

## Value proposition
The prototype reduces the work required to turn historical market data into a consistent, reusable dataset. It exports structured data and adds descriptive charts, historical metrics and a comparison report; it does not provide forecasts or recommendations.

## Wealthtech classification
This is a Wealthtech analytics/data prototype because it supports investment research and decision-making without managing, investing, or custodying client assets.

## Current product scope
### IMPLEMENTED
- Interactive selection of up to five assets (configured defaults or symbols found through Yahoo Finance search) and dates in a local web interface
- Historical data retrieval through yfinance
- Data cleaning, normalization, combination, and sorting with pandas
- Historical price table, close-price chart and OHLC candlesticks based on returned data
- In-memory 15-minute cache of downloaded history to avoid repeated provider requests
- Quote currency per instrument; currency-mismatch warning in comparisons
- Download of filtered data as CSV
- Existing standalone CSV and XLS export script
- Monthly download tracking with a free quota and three subscription tiers
- Cumulative and annualized return metrics for subscribed tiers
- Printable comparison report for 2–3 assets, gated by plan (free: chart; Basic: + returns/CAGR; Intermediate+: + volatility, drawdown, Sharpe)
- Mercado Pago recurring preapproval checkout; subscription status changes only through signed webhooks; unconfirmed checkouts expire after 1 hour (pending deployment configuration)

### PLANNED
- Verified user accounts
- A licensed market-data source before charging for exports

### OUT OF SCOPE
- Asset custody
- Portfolio management
- Trade execution
- Verified user accounts and production billing until payment setup and deployment are complete

## Target user
- Retail investors who want simple access to market and asset data
- Finance students comparing asset performance
- Analysts reviewing market trends across multiple instruments

## Core flow
1. Default assets and ticker fallbacks are configured in `ASSET_TICKERS`; users can also search and add other symbols.
2. The app fetches the historical data from Yahoo Finance (free) through yfinance.
3. The dataset is cleaned and normalized into a consistent structure.
4. The cleaned output is exported to CSV (web) or CSV and Excel (standalone script).
5. The exported dataset can support the user's later review of trends, asset movement and historical performance.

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
This project is modeled as a subscription-based Wealthtech analytics product. The base case assumes:
- Product price / ARPU = MXN 600/month
- Gross Margin = 72%
- Monthly Churn = 4%
- CAC = MXN 3,000, calculated from project assumptions

## Approved base-case unit economics
- CAC = MXN 3,000
- ARPU = MXN 600/month
- Gross Margin = 72%
- Contribution Margin = MXN 432/month
- Monthly Churn = 4%
- Customer Lifetime = 25 months
- LTV = MXN 10,800
- LTV/CAC = 3.6x
- CAC Payback = 6.9 months
- AUM = N/A
- Fee on AUM = N/A
- Assets per user = N/A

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
