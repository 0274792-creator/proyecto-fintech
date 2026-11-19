# AGENTS.md

## FinTech vertical
- Primary vertical: Wealthtech
- What the product does: This project collects market data and provides an investment-analytics data workflow for retail investors. It retrieves historical asset data, cleans and normalizes it, and exports it so the data can support later analysis.
- Why this fits: The prototype supports investor decision-making through prepared market data, but it does not manage customer funds, invest on behalf of customers, or custody client assets.

## Core user flow
1. Default assets and ticker fallbacks are configured in `ASSET_TICKERS`; users can also search Yahoo Finance and add other symbols.
2. The app fetches historical market data from a free third-party source (Yahoo Finance via yfinance), cached in memory for 15 minutes. If the provider fails, or `MARKETLENS_OFFLINE=true`, it serves a saved copy (`snapshots/`, refreshed with `update_snapshots.py`) and says so.
3. Data is normalized and cleaned into a consistent structure, including each instrument's quote currency. Users may convert all prices to MXN or USD with daily Yahoo Finance exchange rates.
4. The cleaned data is exported to CSV (web) or CSV/XLS (standalone script).
5. The exported data can support the user's later review of trends, historical performance, and asset comparisons.

The web MVP lets users select up to five assets, either configured defaults or symbols found through search, and choose dates. Symbols are validated against a conservative pattern; free text and multi-symbol strings are rejected. It includes a real-data table, OHLC candlesticks, CSV export, monthly quotas, tiered historical analytics, and a printable comparison report for 2–3 assets. When compared assets are quoted in different currencies, the report warns that no FX conversion is applied, and beta/alpha are omitted for assets quoted in a different currency than the S&P 500 benchmark.

## MVP subscription proposal (not commercially validated)
- Free: 5 CSV downloads/month; historical data and candlesticks
- Basic: MXN 249/month, 20 CSV downloads; cumulative and annualized historical returns
- Intermediate: MXN 499/month, 100 CSV downloads; heuristic triangle/rectangle annotations and empirical historical scenarios
- Advanced: MXN 999/month, unlimited CSV downloads; same analytics as Intermediate
- Mercado Pago checkout remains disabled until secure configuration and deployment are completed.
- Users can create an account and sign in with a username and password (stored only as salted PBKDF2-SHA256 hashes; 30-day HttpOnly session cookie; 5 failed sign-ins lock that username for 15 minutes). Plans and CSV quotas belong to the account, so they follow the user to any browser; anonymous usage carries over on sign-up, and signing out returns the browser to a free anonymous visitor. Choosing a plan requires being signed in.
- Plan buttons: with Mercado Pago configured they start the real checkout; otherwise, when the server is bound to this computer (or `MARKETLENS_SIMULATED_CHECKOUT=true`), they use a clearly labelled simulated checkout that changes the plan without any charge (switch plans or return to Free). The simulated checkout is refused whenever Mercado Pago is configured.
- Subscription status changes only through signed Mercado Pago webhooks. The checkout return URL never activates a plan; it only shows the status a webhook already recorded. A checkout not confirmed within 1 hour expires so the visitor can start a new one.
- The comparison report is available to every plan, with the same gates: free sees the base-100 chart; Basic adds cumulative return and CAGR; Intermediate/Advanced add volatility, maximum drawdown and Sharpe.
- Pattern annotations and historical scenarios are descriptive only, not forecasts or personalized investment recommendations.
- A server-controlled `MARKETLENS_DEMO=true` preview lets reviewers simulate each plan's feature visibility locally; it does not change subscription state, quotas, checkout, or payment status.
- Proposed feature gates: free = historical data/candles, currency conversion and saved comparisons (with an account); Basic = cumulative/annualized returns, inflation-adjusted returns and the "if you had invested" simulator; Intermediate = patterns, historical scenarios, full risk metrics (Sharpe/Sortino/alpha over CETES or T-bill) and the correlation table; Advanced inherits Intermediate features and has unlimited exports.
- Users can change their password (other sessions are signed out) or delete their account and saved comparisons; both require the current password.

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
- Python 3.12 (code also runs on 3.9+)
- pandas, numpy
- yfinance (free Yahoo Finance data; no paid market-data API)
- xlwt (standalone XLS export); openpyxl is listed but not imported
- Free reference data without API keys: FRED (CETES and 3-month T-bill rates) and the IMF data API (Mexican and US CPI), fetched with curl_cffi (installed with yfinance)
- Python standard library: `http.server` (local web server), `sqlite3` (accounts, sessions, quotas and subscriptions), `hashlib` (PBKDF2 password hashing)
- Mercado Pago subscriptions, driven by signed webhooks (no cost beyond Mercado Pago's commission on successful payments)
- Versions are pinned in `market_data_exports/requirements.txt`

## Known limitations
- Yahoo Finance data is not licensed for commercial redistribution; selling exports requires a licensed data source.
- Accounts have no email verification or password reset yet. Anonymous visitors are still identified by a browser cookie, so an anonymous quota can be reset by clearing cookies.
- Only CSV exports count toward the quota; the on-screen data table is not metered.
- The CETES series is a monthly average and CPI is published with a lag of one to two months; the app states the last month used.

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
