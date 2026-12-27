import os
import sys
from datetime import date

import pandas as pd

from data import fetch_stock_data
from scanner import INDIAN_WATCHLIST

LOG_FILE = "trades.csv"


def get_top_picks(
    tickers: list[str],
    capital: float = 100000.0,
    max_positions: int = 3,
) -> list[dict]:
    """Run the exact Monthly Momentum scan and return the Top N picks."""
    slot_budget = capital / max_positions
    eligible = []

    for ticker in tickers:
        try:
            df = fetch_stock_data(ticker, period="2y")
            df["SMA_200"] = df["Close"].rolling(window=200).mean()
            df["Mom_6M"] = df["Close"].pct_change(126) * 100
            df["Mom_12M"] = df["Close"].pct_change(252) * 100
            df["Mom_Score"] = (df["Mom_6M"] + df["Mom_12M"]) / 2.0
            df = df.dropna()

            if df.empty:
                continue

            latest = df.iloc[-1]
            price = float(latest["Close"])
            sma_200 = float(latest["SMA_200"])
            score = float(latest["Mom_Score"])

            if price > sma_200 and score > 0:
                qty = int((slot_budget * 0.995) // price)
                if qty > 0:
                    eligible.append(
                        {
                            "Date": date.today().isoformat(),
                            "Ticker": ticker,
                            "Entry_Price": round(price, 2),
                            "Qty": qty,
                            "Score": round(score, 2),
                            "Status": "OPEN",
                        }
                    )
        except Exception as e:
            print(f"[Skipped {ticker}: {e}]")

    eligible.sort(key=lambda x: x["Score"], reverse=True)
    return eligible[:max_positions]


def log_trades(capital: float = 100000.0, max_positions: int = 3) -> None:
    """Save this month's Top 3 picks to trades.csv."""
    if os.path.exists(LOG_FILE):
        existing = pd.read_csv(LOG_FILE)
        open_trades = existing[existing["Status"] == "OPEN"]
        if not open_trades.empty:
            print(f"You already have {len(open_trades)} OPEN paper trades in {LOG_FILE}.")
            print("Run `python paper_trade.py status` to check them, or delete trades.csv to start fresh.")
            return

    print(f"Fetching Top {max_positions} NSE picks to log (Capital: ₹{capital:,.0f})...")
    picks = get_top_picks(INDIAN_WATCHLIST, capital=capital, max_positions=max_positions)

    if not picks:
        print("No stocks passed the filter today. Nothing logged.")
        return

    df_new = pd.DataFrame(picks)
    df_new.to_csv(LOG_FILE, index=False)

    print(f"\nSaved {len(picks)} paper trades to {LOG_FILE}:")
    print("-" * 58)
    print(f"{'DATE':<12} {'STOCK':<12} {'ENTRY (₹)':>10} {'QTY':>6} {'COST (₹)':>12}")
    print("-" * 58)
    for p in picks:
        cost = p["Entry_Price"] * p["Qty"]
        print(
            f"{p['Date']:<12} {p['Ticker'].replace('.NS', ''):<12} "
            f"{p['Entry_Price']:>10,.2f} {p['Qty']:>6} {cost:>12,.2f}"
        )


def check_status() -> None:
    """Fetch live prices and calculate P&L for all open paper trades."""
    if not os.path.exists(LOG_FILE):
        print(f"No {LOG_FILE} found. Run `python paper_trade.py log` first.")
        return

    df = pd.read_csv(LOG_FILE)
    open_trades = df[df["Status"] == "OPEN"]

    if open_trades.empty:
        print("No OPEN paper trades found.")
        return

    total_invested = 0.0
    total_current = 0.0

    print("\n" + "=" * 74)
    print(" LIVE PAPER-TRADE PORTFOLIO STATUS")
    print("=" * 74)
    print(
        f"{'STOCK':<12} {'ENTRY (₹)':>10} {'LIVE (₹)':>10} "
        f"{'QTY':>6} {'P&L (₹)':>12} {'P&L (%)':>9}"
    )
    print("-" * 74)

    for _, row in open_trades.iterrows():
        ticker = row["Ticker"]
        entry = float(row["Entry_Price"])
        qty = int(row["Qty"])

        try:
            live_df = fetch_stock_data(ticker, period="5d")
            live_price = float(live_df["Close"].iloc[-1])
        except Exception as e:
            print(f"[Error fetching {ticker}: {e}]")
            continue

        invested = entry * qty
        current_val = live_price * qty
        pnl_rs = current_val - invested
        pnl_pct = (pnl_rs / invested) * 100

        total_invested += invested
        total_current += current_val

        print(
            f"{ticker.replace('.NS', ''):<12} {entry:>10,.2f} {live_price:>10,.2f} "
            f"{qty:>6} {pnl_rs:>+12,.2f} {pnl_pct:>+8.2f}%"
        )

    total_pnl = total_current - total_invested
    total_pnl_pct = (total_pnl / total_invested * 100) if total_invested > 0 else 0.0

    print("-" * 74)
    print(f"Total Invested : ₹{total_invested:,.2f}")
    print(f"Current Value  : ₹{total_current:,.2f}")
    print(f"Total P&L      : ₹{total_pnl:+,.2f} ({total_pnl_pct:+.2f}%)")
    print("=" * 74)


if __name__ == "__main__":
    command = sys.argv[1].lower() if len(sys.argv) > 1 else "status"
    if command == "log":
        log_trades(capital=100000.0, max_positions=3)
    elif command == "status":
        check_status()
    else:
        print("Usage: python paper_trade.py [log | status]")