# AGENTS.md

## FinTech vertical
- Primary vertical: Wealthtech
- What the product does: This project collects market data and provides an investment-analytics data workflow for retail investors. It retrieves historical asset data, cleans and normalizes it, and exports it so the data can support later analysis.
- Why this fits: The prototype supports investor decision-making through prepared market data, but it does not manage customer funds, invest on behalf of customers, or custody client assets.

## Core user flow
1. Assets and tickers are configured in the Python script through `ASSET_TICKERS`.
2. The app fetches historical market data from a third-party source.
3. Data is normalized and cleaned into a consistent structure.
4. The cleaned data is exported to CSV or Excel.
5. The exported data can support the user's later review of trends, historical performance, and asset comparisons.

The web MVP lets users select among configured assets and choose dates. It includes a real-data table, OHLC candlesticks, CSV export, monthly quotas, and tiered historical analytics. It does not accept arbitrary ticker symbols.

## MVP subscription proposal (not commercially validated)
- Free: 5 CSV downloads/month; historical data and candlesticks
- Basic: MXN 249/month, 20 CSV downloads; cumulative and annualized historical returns
- Intermediate: MXN 499/month, 100 CSV downloads; heuristic triangle/rectangle annotations and empirical historical scenarios
- Advanced: MXN 999/month, unlimited CSV downloads; same analytics as Intermediate
- Mercado Pago checkout remains disabled until secure configuration and deployment are completed.
- Pattern annotations and historical scenarios are descriptive only, not forecasts or personalized investment recommendations.
- A server-controlled `MARKETLENS_DEMO=true` preview lets reviewers simulate each plan's feature visibility locally; it does not change subscription state, quotas, checkout, or payment status.
- Proposed feature gates: free = historical data/candles; Basic = cumulative/annualized returns; Intermediate = patterns, historical scenarios, and full risk metrics; Advanced inherits Intermediate features and has unlimited exports.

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

## Technology stack actually used in this repository
- Python 3.12
- pandas
- yfinance
- xlwt
- openpyxl

## Out-of-scope functionality
- Custody of client funds
- Portfolio management
- Investment execution or trade routing
- Brokerage operations
- Lending, BNPL, payments or settlement rails
- Insurance underwriting
- Stablecoin or crypto wallet management
- Regulated wealth-management custody unless implemented later
- Personalized investment recommendations or automated buy/sell directions

## Operating boundaries
This repository is an analytics and market-data prototype. It does not include KYC, account custody, portfolio management, or execution logic. Those capabilities remain out of scope unless explicitly added in a future version of the product.
