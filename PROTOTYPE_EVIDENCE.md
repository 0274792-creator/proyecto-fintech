# Prototype Evidence

## A. Input / Configuration

The web MVP lets users select up to five assets and a start/end date. Default ticker mappings are in `ASSET_TICKERS` in `market_data_exports/market_data_download.py`:

- `Solera`: `SLH`, then `SLERA` if the first ticker does not return usable data
- `S&P 500`: `^GSPC`
- `GLD`: `GLD`

Other symbols can be added through the Yahoo Finance search; they must match a conservative symbol pattern.

## B. Process

Running `market_data_exports/app.py` serves the local dashboard. Its API validates selected assets and dates, retrieves historical data from Yahoo Finance, displays a table and closing-price chart, and returns a filtered CSV. The standalone `market_data_download.py` entry point also retains batch CSV/XLS exports.

The script requests historical data beginning on `2000-01-01`. It raises an error if no usable data is returned for any requested asset.

## C. Output

The repository contains these generated outputs:

- Browser download: one long-form CSV with the selected assets, date range, ticker, and available market fields
- `market_data_exports/market_data_clean.csv` and `market_data_exports/market_data_clean.xls`, written by the standalone batch script

The CSV begins with columns including `date`, asset price and volume fields, and `asset`. The current sample includes historical GLD and S&P 500 data. The XLS file is the corresponding spreadsheet export.

## D. Existing Batch Sample Data

The following is a representative excerpt from the actual CSV output:

```text
date,adj_close_^gspc,close_^gspc,high_^gspc,low_^gspc,open_^gspc,volume_^gspc,asset,adj_close_gld,close_gld,high_gld,low_gld,open_gld,volume_gld
2004-11-18,,,,,,,GLD,44.380001068115234,44.380001068115234,44.4900016784668,44.06999969482422,44.43000030517578,5992000.0
2004-11-19,,,,,,,GLD,44.779998779296875,44.779998779296875,44.91999816894531,44.470001220703125,44.4900016784668,11655300.0
2004-11-22,,,,,,,GLD,44.95000076293945,44.95000076293945,44.970001220703125,44.740001373291016,44.75,11996000.0
```

This excerpt documents an existing batch export artifact, whose previous output format is wide. The web MVP instead returns a long-form selected-date CSV with an `asset` and `ticker` per row.

## E. Implemented Features

- Hardcoded asset and ticker configuration
- Ticker alternatives for Solera
- Historical market-data retrieval through yfinance
- Exception and empty-response handling
- Date normalization
- Asset and ticker metadata assignment during processing
- Combination of successful asset datasets
- Sorting by asset and date
- Column-name normalization
- CSV export
- XLS export using xlwt
- Local interactive asset/date dashboard with market-data table and close-price chart
- CSV export quota tracking in SQLite: 5 free, 20 Basic, 100 Intermediate, and unlimited Advanced exports per UTC calendar month
- Proposed monthly tiers: MXN 249 Basic, MXN 499 Intermediate, and MXN 999 Advanced
- Cumulative and annualized historical return calculations for an authorized paid-plan status
- OHLC candlestick chart, limited to 90 recent daily observations in the browser view
- Heuristic triangle and rectangle annotations for Intermediate/Advanced plan status
- Historical overlapping-window scenarios (21, 63, 252 sessions when data allows) for Intermediate/Advanced
- Mercado Pago recurring-preapproval checkout; subscription status updated only by signed webhooks; unconfirmed checkouts expire after 1 hour
- Printable 2–3 asset comparison report, gated by plan, with quote-currency labels and a mixed-currency warning
- 15-minute in-memory cache of downloaded market history

## F. Not Yet Implemented

- Portfolio management
- Trade execution
- Verified accounts and production quota enforcement
- Production payment activation (checkout remains unavailable until configuration and deployment)
- Subscription cancellation and self-service management
- Customer acquisition tracking
- Actual AUM

## G. Prototype Limitations

The MVP depends on Yahoo Finance availability, and Yahoo Finance data is not licensed for commercial redistribution. Only CSV exports are metered; the on-screen table is not. It uses an anonymous browser cookie, which can be reset and must not be treated as production identity or anti-abuse protection. Mercado Pago checkout cannot start without an access token, webhook secret, and public HTTPS deployment. Proposed prices, monthly quotas and plan feature tiers have not been commercially validated. Pattern detection is heuristic and scenarios use overlapping historical windows; both may mislead if interpreted as future signals. Neither is a forecast or investment recommendation. The product still does not provide verified accounts, subscription cancellation management, custody, portfolio management, or trade execution.
