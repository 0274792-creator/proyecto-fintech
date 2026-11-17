# SPEC.md

## Problem
Retail investors and finance students need access to usable market data, but the process is fragmented across sources and data formats. This project addresses that workflow gap by retrieving historical market data, normalizing it, and exporting it in a clean format that can support later analysis.

## Value proposition
The prototype reduces the work required to turn historical market data into a consistent, reusable dataset. It supports analysis by exporting structured data; it does not itself provide advanced analysis or charting.

## Wealthtech classification
This is a Wealthtech analytics/data prototype because it supports investment research and decision-making without managing, investing, or custodying client assets.

## Current product scope
### IMPLEMENTED
- Interactive asset and date selection in a local web interface
- Historical data retrieval through yfinance
- Data cleaning, normalization, combination, and sorting with pandas
- Historical price table and a simple close-price chart based on returned data
- Download of filtered data as CSV
- Existing standalone CSV and XLS export script
- Monthly download tracking with a free quota and three subscription tiers
- Cumulative and annualized return metrics for subscribed tiers
- Mercado Pago recurring preapproval flow and signed webhook support, pending deployment configuration

### PLANNED
- Additional analysis views and reporting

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
1. The asset and ticker set is configured in `ASSET_TICKERS` in the Python script.
2. The app fetches the historical data from a market data provider.
3. The dataset is cleaned and normalized into a consistent structure.
4. The cleaned output is exported to CSV and Excel.
5. The exported dataset can support the user's later review of trends, asset movement and historical performance.

## Technical architecture
The local Python HTTP server serves the web interface and its data endpoints. The interface sends asset and inclusive date filters to `market_data_download.py`, which retrieves market data through yfinance. pandas normalizes the results and returns them to the browser for the table and simple chart, or exports the filtered rows as CSV. The standalone script also retains CSV and XLS exports through pandas and xlwt. The local interface is a development MVP, not a production deployment.

## Inputs
The current interface accepts asset and date-range selections. Ticker mappings remain configured in `ASSET_TICKERS`, including Solera with `SLH` and `SLERA` as alternatives, `^GSPC`, and `GLD`.

## Processing
The script handles ticker alternatives, exceptions, empty responses, possible MultiIndex columns, date conversion, metadata assignment, concatenation, sorting, column-name normalization, and removal of the final ticker column.

## Outputs
The web MVP downloads the selected historical rows as CSV. The standalone script continues to write `market_data_exports/market_data_clean.csv` and `market_data_exports/market_data_clean.xls` for downstream analysis.

## Data model explained in plain language
Each row in the exported dataset represents one trading day for one asset. A row contains the date, the asset label, the ticker, the daily price points (open, high, low, close), and the trading volume. This makes it easy to compare how different assets evolved over time in a single table.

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
- yfinance
- xlwt
- openpyxl

These are the dependencies listed for the repository. `openpyxl` is listed but is not directly imported by the current script; the executed XLS export uses `xlwt`.

## Current limitations
The MVP currently uses an anonymous browser cookie rather than verified user accounts. Its proposed tiers are: free (5 CSV downloads/month), Basic (MXN 249/month, 20 downloads), Intermediate (MXN 499/month, 100 downloads), and Advanced (MXN 999/month, unlimited downloads). Paid tiers unlock cumulative and annualized historical return calculations. Mercado Pago checkout code is present but disabled unless access token, webhook secret, and a public HTTPS base URL are configured. The local prototype cannot reliably prevent quota circumvention and is not ready to process production subscriptions until authentication, cancellation management, deployment security, commercial approval, and sandbox/production payment testing are complete. The chart and metrics are historical information, not investment recommendations.

## Future product direction
A later version could add interactive ticker selection, richer analysis views, and improved reporting while preserving the current retrieval and export workflow. These are planned directions, not current capabilities.
