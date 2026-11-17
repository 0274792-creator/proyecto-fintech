from pathlib import Path

import pandas as pd
import xlwt
import yfinance as yf

from market_catalog import valid_symbol

ASSET_TICKERS = {
    "Solera": ["SLH", "SLERA"],
    "S&P 500": ["^GSPC"],
    "GLD": ["GLD"],
}

OUTPUT_DIR = Path(__file__).resolve().parent
CSV_PATH = OUTPUT_DIR / "market_data_clean.csv"
XLS_PATH = OUTPUT_DIR / "market_data_clean.xls"


def fetch_ticker_data(
    asset_name: str,
    tickers: list[str],
    start_date: str = "2000-01-01",
    end_date: str | None = None,
):
    for ticker in tickers:
        try:
            df = yf.download(
                ticker,
                start=start_date,
                end=end_date,
                auto_adjust=False,
                actions=False,
                progress=False,
                threads=True,
                ignore_tz=True,
            )
        except Exception:
            continue

        if df is None or df.empty:
            continue

        if isinstance(df.columns, pd.MultiIndex):
            ticker_level = next(
                (level for level in range(df.columns.nlevels)
                 if ticker in df.columns.get_level_values(level)),
                None,
            )
            if ticker_level is not None:
                df = df.xs(ticker, axis=1, level=ticker_level, drop_level=True)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
        df = df.copy()

        df = df.reset_index()
        if "Date" in df.columns:
            df = df.rename(columns={"Date": "date"})
        elif "index" in df.columns:
            df = df.rename(columns={"index": "date"})

        if "date" not in df.columns:
            continue

        df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
        df.columns = [
            str(column).strip().lower().replace(" ", "_") for column in df.columns
        ]
        df["asset"] = asset_name
        df["ticker"] = ticker
        return df[["date", "asset", "ticker", *[
            column for column in df.columns if column not in {"date", "asset", "ticker"}
        ]]]

    return None


def download_market_data(
    asset_names: list[str] | None = None,
    start_date: str = "2000-01-01",
    end_date: str | None = None,
):
    frames = []
    selected_assets = asset_names or list(ASSET_TICKERS)
    unknown_assets = {asset for asset in selected_assets
                      if asset not in ASSET_TICKERS and not valid_symbol(asset)}
    if unknown_assets:
        raise ValueError(f"Unknown assets: {', '.join(sorted(unknown_assets))}")

    for asset_name in selected_assets:
        tickers = ASSET_TICKERS.get(asset_name, [asset_name.upper()])
        df = fetch_ticker_data(asset_name, tickers, start_date, end_date)
        if df is not None:
            frames.append(df)
        else:
            print(f"No historical data available for {asset_name} from Yahoo Finance.")

    if not frames:
        raise ValueError("No available historical market data was returned for the requested assets.")

    combined = pd.concat(frames, ignore_index=True)
    return combined.sort_values(["asset", "date"]).reset_index(drop=True)


def export_to_xls(dataframe: pd.DataFrame):
    workbook = xlwt.Workbook()
    sheet = workbook.add_sheet("MarketData")

    headers = list(dataframe.columns)
    for col_idx, header in enumerate(headers):
        sheet.write(0, col_idx, header)

    for row_idx, row in enumerate(dataframe.itertuples(index=False), start=1):
        for col_idx, value in enumerate(row):
            if pd.isna(value):
                sheet.write(row_idx, col_idx, "")
            else:
                sheet.write(row_idx, col_idx, value)

    workbook.save(str(XLS_PATH))


def export_data(cleaned_df: pd.DataFrame):
    cleaned_df.to_csv(CSV_PATH, index=False)
    export_to_xls(cleaned_df)
    print(f"Saved clean CSV to: {CSV_PATH}")
    print(f"Saved Excel file to: {XLS_PATH}")


def main():
    data = download_market_data()
    export_data(data)


if __name__ == "__main__":
    main()
