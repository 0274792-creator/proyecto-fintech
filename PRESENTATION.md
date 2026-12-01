# PRESENTATION.md

> **Superseded on 30 Nov 2026.** The figures in this file are the August 2026 version (ARPU MXN 600, churn 4%, CAC MXN 3,000). The current numbers come from `modelo/MarketLens_Modelo_Financiero.xlsx`, summarized in AGENTS.md, LEGAL.md and PROBLEM_VALIDATION.md.


## SLIDE 1 — PROJECT OVERVIEW

### SLIDE TITLE
Wealthtech Investment Analytics Platform

### EXACT TEXT TO PUT ON THE SLIDE
- FinTech vertical: Wealthtech
- Product: Investment-analytics market-data workflow for retail investors, finance students, and analysts
- Value proposition: Turn retrieved market data into clean, usable datasets that can support later analysis

### SUGGESTED VISUAL / LAYOUT
- Left: simple headline with project name
- Center: vertical label and one-line product description
- Right: short value-proposition statement in a highlight box

### SPEAKER NOTES
This project sits in Wealthtech because it supports investor decision-making with data, not custody or asset management. The product is a market-data and analytics workflow that retrieves historical prices, cleans them, and exports usable datasets for analysis.

---

## SLIDE 2 — THE PROBLEM

### SLIDE TITLE
The Problem

### EXACT TEXT TO PUT ON THE SLIDE
Retail investors, finance students, and analysts often face fragmented market data, inconsistent formats, and manual work before analysis can begin. This project addresses that gap by retrieving historical market data, standardizing it, and exporting clean datasets for review and comparison.

### SUGGESTED VISUAL / LAYOUT
- 3-column layout: Fragmented data, inconsistent formats, manual cleanup
- Large central callout: “Gap: clean, exportable historical market data”

### SPEAKER NOTES
The issue is not that the data is unavailable; it is that the data is spread across sources and arrives in formats that are not immediately ready for analysis. This project reduces friction by fetching historical data and producing a structured table that is easier to work with.

---

## SLIDE 3 — TARGET USER

### SLIDE TITLE
Target User

### EXACT TEXT TO PUT ON THE SLIDE
- Retail investors: They use the product to review asset data and compare historical performance.
- Finance students: They use it to study market behavior and analyze datasets in a structured way.
- Analysts: They use it to review trends and compare multiple assets over time.
- Primary target user: Retail investors

### SUGGESTED VISUAL / LAYOUT
- Three user cards across the slide
- A highlighted badge for the primary target user

### SPEAKER NOTES
The documentation supports retail investors as the primary audience, while finance students and analysts are also natural users of the data pipeline. The project is designed to make market data more accessible and easier to analyze, rather than to provide brokerage or custody functions.

---

## SLIDE 4 — SOLUTION & VALUE PROPOSITION

### SLIDE TITLE
Solution & Value Proposition

### EXACT TEXT TO PUT ON THE SLIDE
CURRENTLY IMPLEMENTED
- Retrieves historical market data
- Cleans and normalizes the data
- Creates usable datasets
- Exports data to CSV and Excel
- Exports data that can support historical performance analysis

FUTURE / NOT CURRENTLY IMPLEMENTED
- Asset custody
- Portfolio management
- Trade execution
- Brokerage operations
- Full wealth-management workflow

### SUGGESTED VISUAL / LAYOUT
- Two-panel slide with green left panel for current implementation and gray right panel for future scope

### SPEAKER NOTES
The product does what the repository actually supports today: fetch, clean, and export data. It does not currently manage client assets or execute trades, and those functions remain outside the current scope. That distinction matters because it keeps the project grounded in the actual code and repo implementation.

---

## SLIDE 5 — CORE USER FLOW

### SLIDE TITLE
Core User Flow

### EXACT TEXT TO PUT ON THE SLIDE
1. User picks up to 5 assets (defaults in `ASSET_TICKERS` or Yahoo Finance search)
2. Platform retrieves historical market data
3. Data is cleaned and normalized
4. Dataset is exported
5. User reviews and analyzes the exported dataset

User value: The flow turns raw market data into a structured, usable dataset that supports analysis and comparison.

### SUGGESTED VISUAL / LAYOUT
- 5-step horizontal flow diagram with arrows
- Small callout under the diagram with one-line user value

### SPEAKER NOTES
The flow is simple and consistent with the actual repository. The product starts from a target asset, gets its historical data, standardizes it, and delivers a clean dataset for investigation and review. The value is lower friction before analysis begins.

---

## SLIDE 6 — UNIT ECONOMICS

### SLIDE TITLE
Unit Economics

### EXACT TEXT TO PUT ON THE SLIDE
ACQUISITION FUNNEL
- MXN 60,000 monthly ad spend
- ÷ MXN 18 CPC
- ≈ 3,333 clicks

- 3,333 × 3%
- ≈ 100 signups

- 100 × 20%
- = 20 paying customers

- MXN 60,000 / 20
- = MXN 3,000 CAC

PROJECT ASSUMPTIONS:
- Monthly ad spend = MXN 60,000
- CPC = MXN 18
- Landing-page conversion = 3%
- Signup-to-paid conversion = 20%
- ARPU = MXN 600/month
- Gross Margin = 72%
- Monthly Churn = 4%

CALCULATED VALUES:
- Paying customers = 20/month
- CAC = MXN 3,000
- Contribution Margin = MXN 432/month
- Customer Lifetime = 25 months
- LTV = MXN 10,800
- LTV/CAC = 3.6x
- CAC Payback = 6.9 months

### SUGGESTED VISUAL / LAYOUT
- Two stacked sections: funnel + financial summary
- Top: funnel math in a clean formula block
- Bottom: assumptions and calculated values in side-by-side columns

### SPEAKER NOTES
This is the approved base-case model. The funnel shows how the CAC is calculated from disciplined assumptions, while the bottom section separates assumptions from values that are calculated from them. The important point is that CAC is not a benchmark; it is a derived value from the project’s acquisition model.

---

## SLIDE 7 — WEALTHTECH VERTICAL FIT

### SLIDE TITLE
Wealthtech Vertical Fit

### EXACT TEXT TO PUT ON THE SLIDE
Why this project fits Wealthtech:
- It supports investment research and market-data analysis for users making financial decisions.
- It helps users analyze asset performance and compare market trends.

AUM = N/A
Fee on AUM = N/A
Assets per user = N/A

Reason:
The platform provides investment analytics and market data but does not manage, invest, or custody client assets.

OUT OF SCOPE:
- Asset custody
- Portfolio management
- Trade execution

### SUGGESTED VISUAL / LAYOUT
- Top banner: “Wealthtech”
- Mid section: N/A metrics with explicit explanation
- Bottom: out-of-scope functions highlighted in red or gray

### SPEAKER NOTES
This is a Wealthtech-aligned analytics project, not a brokerage or custody platform. AUM-related metrics do not apply because the product does not hold or manage client assets. The repo is intentionally limited to market-data retrieval and analysis.

---

## SLIDE 8 — TECHNICAL IMPLEMENTATION

### SLIDE TITLE
Technical Implementation

### EXACT TEXT TO PUT ON THE SLIDE
Technology stack in the repository:
- Python: orchestrates the workflow (standard-library web server and SQLite)
- pandas / numpy: clean, structure and analyze the dataset
- yfinance: retrieves free historical asset data from Yahoo Finance
- xlwt: writes Excel output (openpyxl listed, not used)
- Mercado Pago signed webhooks: drive subscription status

Relevant repository files:
- market_data_exports/market_data_download.py
- market_data_exports/market_data_clean.csv

### SUGGESTED VISUAL / LAYOUT
- Tech stack shown as 5 labeled chips
- Below: file list with repo paths

### SPEAKER NOTES
This slide is intentionally grounded in the repository. The script downloads historical data, cleans it, and exports a CSV and Excel file. The project uses Python and market-data libraries to create an analyst-friendly dataset rather than a full brokerage or wealth-management stack.

---

## SLIDE 9 — CURRENT PROGRESS

### SLIDE TITLE
Current Progress

### EXACT TEXT TO PUT ON THE SLIDE
CURRENTLY WORKING:
- Historical market-data retrieval
- Data cleaning / normalization
- CSV / Excel export
- Project documentation
- Unit-economics model

Also implemented in the repository:
- Asset-specific historical data download for selected tickers
- Data export pipeline for clean market datasets

NEXT STEPS:
- Expand asset coverage and supported tickers
- Add richer analysis views on the exported dataset
- Improve reporting and documentation around the data workflow

### SUGGESTED VISUAL / LAYOUT
- Two sections: “Currently working” and “Next steps”
- A smaller note below listing the actual implemented data pipeline

### SPEAKER NOTES
The project is clearly operational for its current scope: market-data retrieval, cleanup, and export. The next steps are not a claim of current capability; they are logical extensions of the existing workflow and the same market-data product direction.

---

## SLIDE 10 — SOURCES

### SLIDE TITLE
Sources

### EXACT TEXT TO PUT ON THE SLIDE
TradingView Plus
- USD 29.95/month billed annually
- https://www.tradingview.com/pricing/

Koyfin Plus
- USD 39/month
- https://www.koyfin.com/pricing/

Finviz Elite
- USD 39.50/month
- https://finviz.com/elite.ashx

Accessed: August 27, 2026

These comparable prices inform the MXN 600/month project pricing assumption; MXN 600 is not itself an external benchmark.

### SUGGESTED VISUAL / LAYOUT
- Three source cards, one per comparable product
- One small callout at the bottom explaining the pricing assumption

### SPEAKER NOTES
These are the publicly listed comparable prices used to inform the project pricing assumption. They help anchor the idea that a subscription-based analytics product can sit in a certain price band, but the final MXN 600/month value remains a project assumption rather than a direct external benchmark.

---

## SUPPLEMENTAL SLIDE 11 — CURRENT PROTOTYPE EVIDENCE
### SLIDE TITLE
Prototype Evidence
### EXACT TEXT TO PUT ON THE SLIDE
- Output exists: `market_data_clean.csv`
- Output exists: `market_data_clean.xls`
- Actual CSV fields include date, asset-specific OHLC/volume fields, and asset
- Sample: 2004-11-18, GLD, close 44.380001068115234
### SUGGESTED VISUAL / LAYOUT
Show a small excerpt of the CSV beside the two output filenames.
### SPEAKER NOTES
These repository files demonstrate actual retrieval and export. They do not demonstrate charts, recommendations, or portfolio management.

## SUPPLEMENTAL SLIDE 12 — DATA FLOW
### SLIDE TITLE
Repository Data Flow
### EXACT SLIDE CONTENT
`ASSET_TICKERS` → Python → yfinance → pandas → CSV/XLS → analysis

Configured assets include S&P 500, Nasdaq, IPC México and GLD.
### SUGGESTED VISUAL / LAYOUT
Six connected blocks with the configured assets shown at the input.
### SPEAKER NOTES
The asset list is currently edited in the Python script. The exported dataset can then be used for analysis outside the current script.

## SUPPLEMENTAL SLIDE 13 — LIMITATIONS & NEXT DIRECTION
### SLIDE TITLE
Limitations & Next Direction
### EXACT SLIDE CONTENT
LIMITATIONS
- Anonymous local browser identity, not a verified user account
- Mercado Pago checkout requires credentials and public HTTPS deployment
- Yahoo Finance data availability and latency are external dependencies
- No portfolio management, custody, or trading

NEXT DIRECTION
- Production-grade authentication and subscription management
- More risk analytics and reporting
- Validate proposed plan prices and quotas with users
### SUGGESTED VISUAL / LAYOUT
Two-column limitations and future-direction layout.
### SPEAKER NOTES
The next direction is deliberately separated from current capability. It extends the existing data workflow without claiming that these functions already exist.

## SUPPLEMENTAL SLIDE 14 — IMPLEMENTATION BOUNDARY
### SLIDE TITLE
Implementation Boundary
### EXACT SLIDE CONTENT
IMPLEMENTED: asset/date selection (up to 5), historical retrieval with 15-min cache, OHLC candlesticks, price table, CSV export, SQLite monthly quota tracking, cumulative/annualized returns, plan-gated comparison report with currency warnings, webhook-driven subscription status

INTERMEDIO/AVANZADO PROPOSAL: heuristic triangle/rectangle detection and historical overlapping-window scenarios (21/63/252 sessions where data permits)

CONFIGURATION PENDING: Mercado Pago recurring checkout credentials, public HTTPS deployment, production identity and cancellation workflow

OUT OF SCOPE: customer acquisition tracking, AUM management, custody, portfolio management, trade execution
### SUGGESTED VISUAL / LAYOUT
Full-width boundary line with implemented functions on the left and excluded functions on the right.
### SPEAKER NOTES
The plans are an initial proposal: free has five CSV downloads monthly; Basic is MXN 249 for 20, Intermediate MXN 499 for 100, and Advanced MXN 999 for unlimited exports. Candlesticks are informational; cumulative and annualized returns are included from Basic. Intermediate and Advanced add heuristic chart patterns and historical scenarios. Pattern detection can produce false positives, and overlapping historical windows are not future probabilities or recommendations. The implementation tracks these limits locally, but checkout stays disabled until securely configured. Do not present this as a live payment product until Mercado Pago sandbox and production flows have been verified.

---
