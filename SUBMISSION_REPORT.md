# FIN506 Project Submission Report

> **Superseded on 30 Nov 2026.** The figures in this file are the August 2026 version (ARPU MXN 600, churn 4%, CAC MXN 3,000). The current numbers come from `modelo/MarketLens_Modelo_Financiero.xlsx`, summarized in AGENTS.md, LEGAL.md and PROBLEM_VALIDATION.md.


## 1. Executive Summary

This project is a Wealthtech market-data and investment-analytics MVP. Its local web interface lets a visitor select assets and dates, retrieve historical data through yfinance, inspect a table/chart, and export CSV. SQLite tracks monthly download quotas; paid-plan logic unlocks cumulative and annualized historical return metrics. Mercado Pago recurring preapproval and webhook verification are implemented but inactive until deployment credentials and a public HTTPS URL are configured. The prototype uses an anonymous browser cookie, not verified account identities, so it is not ready for production billing or reliable quota enforcement. Custody, portfolio management and trade execution remain out of scope.

The modeled business is a subscription-based analytics/data-access product. Its approved base case uses ARPU of MXN 600/month, CAC of MXN 3,000, contribution margin of MXN 432/month, customer lifetime of 25 months, LTV of MXN 10,800, LTV/CAC of 3.6x, and CAC payback of 6.9 months.

## 2. FinTech Problem

Market data can be fragmented across sources and inconsistent in structure. Before users can compare assets or inspect historical performance, they may need to retrieve, clean, and reorganize data. This project addresses that workflow gap by producing a consistent exportable dataset.

## 3. Target User

The documented users are retail investors, finance students, and analysts. Retail investors are the primary target user because the project is positioned as an accessible analytics and market-data tool. Finance students can use structured historical data for study, while analysts can use it to review trends and compare instruments.

## 4. Proposed Solution

The current solution retrieves historical market data, cleans and normalizes it, displays a simple historical price chart, and exports filtered CSV files. Paid tiers also expose historical cumulative and annualized return calculations. These are descriptive historical metrics, not predictions or recommendations.

## 5. Wealthtech Vertical

The project fits Wealthtech because it supports investment research and decision-making through market data. It does not manage, invest, or custody client assets. Therefore, AUM, Fee on AUM, and Assets per user are N/A.

## 6. Current Prototype

The web app is served by `market_data_exports/app.py` and uses `market_data_exports/market_data_download.py`, which defines default assets and ticker alternatives; users can also add symbols found through Yahoo Finance search (up to five per query). yfinance retrieves data (cached for 15 minutes) and pandas normalizes it, including each instrument's quote currency. The web interface provides real-data tables, closing-price and OHLC charts, filtered CSV downloads, and a plan-gated 2–3 asset comparison report. The standalone script also retains CSV/XLS batch export.

## 7. Technical Architecture

The architecture is:

```text
Browser -> local Python server -> yfinance -> pandas -> table/chart or CSV download
						 -> SQLite monthly quota and subscription status
						 -> Mercado Pago signed webhooks update subscription status (configuration pending)
```

Python orchestrates the workflow. yfinance retrieves historical data. pandas and numpy handle DataFrame processing and metrics, date and column normalization, combination, sorting, and CSV output. xlwt writes the XLS workbook. openpyxl is listed as a dependency but is not directly imported by the current script, so it is not part of the executed pipeline.

## 8. Data Pipeline

For each selected asset, the script attempts data retrieval. It handles exceptions and empty responses, resets the returned index, standardizes the date field, and adds asset, ticker and currency metadata. Successful frames are concatenated, sorted by asset and date, normalized to lowercase underscore-separated column names, and exported. The ticker column is kept so each row identifies its instrument.

## 9. Prototype Evidence

The repository contains both `market_data_clean.csv` and `market_data_clean.xls`. The CSV begins with a date field, asset-specific price and volume fields, and an asset field. For example, the actual CSV includes GLD rows dated `2004-11-18`, `2004-11-19`, and `2004-11-22`, with close prices of `44.380001068115234`, `44.779998779296875`, and `44.95000076293945`, respectively. These rows demonstrate that historical data was exported; they do not demonstrate a charting or recommendation layer.

## 10. Business Model

The financial model retains its separately approved ARPU assumption of MXN 600/month. In the product prototype, the initial proposed tiers are: free (5 CSV downloads/month), Basic (MXN 249/month, 20 downloads), Intermediate (MXN 499/month, 100 downloads), and Advanced (MXN 999/month, unlimited downloads). Paid plans unlock cumulative and annualized historical returns. These tier prices and quotas are product proposals, not the approved unit-economics inputs. Mercado Pago checkout code and recurring preapproval verification are implemented, but no real payment can start until access credentials, webhook secret and public HTTPS deployment are provided and the user explicitly authorizes a plan. The anonymous browser identity is a prototype limitation; production billing requires verified accounts, cancellation management, deployment hardening and end-to-end payment tests.

## 11. Unit Economics

### Approved project assumptions

- Monthly advertising spend = MXN 60,000
- CPC = MXN 18
- Landing-page conversion = 3%
- Signup-to-paid conversion = 20%
- ARPU / price = MXN 600/month
- Gross Margin = 72%
- Monthly Churn = 4%

### Calculated values

- Clicks: MXN 60,000 / MXN 18 ≈ 3,333
- Signups: 3,333 × 3% ≈ 100
- New paying customers: 100 × 20% = 20/month
- CAC: MXN 60,000 / 20 = MXN 3,000
- Contribution Margin: MXN 600 × 72% = MXN 432/month
- Customer Lifetime: 1 / 4% = 25 months
- LTV: MXN 432 × 25 = MXN 10,800
- LTV/CAC: MXN 10,800 / MXN 3,000 = 3.6x
- CAC Payback: MXN 3,000 / MXN 432 = 6.9 months when rounded to one decimal

## 12. Detailed Metric Calculations

CAC is the acquisition cost per paying customer. It is calculated as monthly advertising spend divided by new paying customers: MXN 60,000 / 20 = MXN 3,000. ARPU is the modeled monthly price of MXN 600. Gross Margin is the approved assumption of 72%. Contribution Margin is calculated as MXN 600 × 72% = MXN 432/month.

Monthly Churn is the approved assumption of 4%. Customer Lifetime is calculated as 1 / 4% = 25 months. LTV uses contribution margin rather than revenue: MXN 432 × 25 = MXN 10,800. LTV/CAC is MXN 10,800 / MXN 3,000 = 3.6x. CAC Payback is MXN 3,000 / MXN 432 = 6.9 months when rounded to one decimal.

## 13. Assumption Justification

The advertising spend, CPC, conversion rates, gross margin, and churn are project assumptions, not claimed industry benchmarks. Spend represents the planned acquisition budget; CPC represents the modeled traffic cost; landing-page and signup-to-paid conversion represent modeled funnel rates. ARPU is a project pricing assumption informed by the approved comparable prices from TradingView Plus, Koyfin Plus, and Finviz Elite. Gross Margin recognizes direct variable costs in the model. Churn represents a modeled monthly retention rate.

If traffic costs more or conversion rates are worse, paying customers fall and CAC rises. If gross margin is lower, contribution margin and LTV fall and payback lengthens. If churn is higher, customer lifetime and LTV fall. These sensitivities are directional consequences of the formulas, not additional scenarios or new assumptions.

## 14. Wealthtech-Specific Metrics

- AUM = N/A because the product does not manage client assets.
- Fee on AUM = N/A because the product does not charge a management fee on assets it manages.
- Assets per user = N/A because the product does not hold or manage user assets.

## 15. Current Limitations

The MVP depends on external market data and currently identifies visitors with an anonymous browser cookie rather than verified accounts. Payment checkout is disabled until securely configured and tested in a public deployment. Yahoo Finance data is not licensed for commercial redistribution. It does not include portfolio management, trading, acquisition tracking, or actual AUM.

## 16. Future Development

Reasonable future direction includes verified accounts, a licensed market-data source, FX-converted comparisons, and richer reporting. These are planned directions only and are not current repository functionality.

## 17. Conclusion

The repository demonstrates a functioning market-data retrieval and export workflow that fits a Wealthtech analytics use case. Its business model and unit economics are modeled separately from the current technical implementation. Maintaining that distinction keeps the project technically accurate and financially defensible.

## 18. Sources

- TradingView Plus: USD 29.95/month billed annually, https://www.tradingview.com/pricing/
- Koyfin Plus: USD 39/month, https://www.koyfin.com/pricing/
- Finviz Elite: USD 39.50/month, https://finviz.com/elite.ashx
- Accessed: August 27, 2026

These comparable prices inform the MXN 600/month project pricing assumption; MXN 600 is not itself an external benchmark.
