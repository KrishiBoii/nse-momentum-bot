import numpy as np
import pandas as pd


def add_signals(
    df: pd.DataFrame, short_window: int = 20, long_window: int = 50
) -> pd.DataFrame:
    """Add moving averages and a daily trend signal (1 = Buy/Hold, 0 = Cash)."""
    out = df.copy()
    out["SMA_Short"] = out["Close"].rolling(window=short_window).mean()
    out["SMA_Long"] = out["Close"].rolling(window=long_window).mean()

    # 1 when short-term trend is above long-term trend, else 0
    out["Signal"] = np.where(out["SMA_Short"] > out["SMA_Long"], 1, 0)

    # Shift signal by 1 day so we only act on information known BEFORE the market opens
    out["Position"] = out["Signal"].shift(1).fillna(0).astype(int)
    return out.dropna().copy()


def calculate_position_size(
    capital: float,
    entry_price: float,
    stop_loss_pct: float = 0.03,
    risk_per_trade_pct: float = 0.01,
) -> int:
    """Calculate share quantity so hitting the stop-loss loses at most risk_per_trade_pct."""
    if entry_price <= 0 or capital <= 0:
        return 0

    max_loss_amount = capital * risk_per_trade_pct
    loss_per_share = entry_price * stop_loss_pct
    shares_by_risk = int(max_loss_amount // loss_per_share)
    max_affordable_shares = int(capital // entry_price)

    return min(shares_by_risk, max_affordable_shares)


if __name__ == "__main__":
    from data import fetch_stock_data

    df = fetch_stock_data("RELIANCE.NS", period="5y")
    df = add_signals(df)

    print(df[["Close", "SMA_Short", "SMA_Long", "Signal"]].tail())

    latest_price = float(df["Close"].iloc[-1])
    qty = calculate_position_size(capital=100000, entry_price=latest_price)
    print(f"\nExample with ₹100,000 capital at ₹{latest_price:.2f}/share:")
    print(f"Max shares to buy (3% stop-loss, 1% max account risk): {qty} shares")