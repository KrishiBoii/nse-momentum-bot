import pandas as pd
import yfinance as yf


def fetch_stock_data(ticker: str, period: str = "5y") -> pd.DataFrame:
    """Download daily OHLCV data adjusted for splits and dividends."""
    df = yf.download(ticker, period=period, auto_adjust=True, progress=False)

    if df.empty:
        raise ValueError(
            f"No data returned for '{ticker}'. Check the ticker symbol or internet connection."
        )

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna().copy()
    df.index = pd.to_datetime(df.index)
    return df


if __name__ == "__main__":
    ticker = "RELIANCE.NS"
    data = fetch_stock_data(ticker, period="5y")

    print(f"Loaded {len(data)} trading days for {ticker}")
    print(f"Date range: {data.index.min().date()} to {data.index.max().date()}\n")
    print(data.tail())
    