import numpy as np
import pandas as pd

from data import fetch_stock_data
from main import calculate_nse_delivery_cost
from scanner import INDIAN_WATCHLIST


def run_monthly_momentum_backtest(
    tickers: list[str],
    period: str = "5y",
    initial_capital: float = 100000.0,
    max_positions: int = 3,
) -> None:
    print(f"Downloading {period} data for {len(tickers)} NSE stocks...")
    stock_data: dict[str, pd.DataFrame] = {}

    for ticker in tickers:
        try:
            df = fetch_stock_data(ticker, period=period)
            df["SMA_200"] = df["Close"].rolling(window=200).mean()
            df["Mom_6M"] = df["Close"].pct_change(126) * 100   # ~6 months
            df["Mom_12M"] = df["Close"].pct_change(252) * 100  # ~12 months
            df["Mom_Score"] = (df["Mom_6M"] + df["Mom_12M"]) / 2.0

            # Shift by 1 day so decisions at today's Open use only yesterday's data
            df["Prev_Close"] = df["Close"].shift(1)
            df["Prev_SMA_200"] = df["SMA_200"].shift(1)
            df["Prev_Score"] = df["Mom_Score"].shift(1)

            df = df.dropna().copy()
            if not df.empty:
                stock_data[ticker] = df
        except Exception as e:
            print(f"[Skipped {ticker}: {e}]")

    if not stock_data:
        print("No stock data loaded.")
        return

    all_dates = sorted(set().union(*(df.index for df in stock_data.values())))

    cash = initial_capital
    positions: dict[str, dict] = {}
    equity_curve = []
    trades = []
    total_charges_paid = 0.0
    last_rebalance_month = None

    for date in all_dates:
        current_month = (date.year, date.month)

        # Rebalance once on the first trading day of each month
        if current_month != last_rebalance_month:
            last_rebalance_month = current_month

            # 1. Rank eligible stocks (above 200-day MA and positive momentum)
            candidates = []
            for ticker, df in stock_data.items():
                if date not in df.index:
                    continue
                row = df.loc[date]
                if float(row["Prev_Close"]) > float(row["Prev_SMA_200"]) and float(row["Prev_Score"]) > 0:
                    candidates.append((float(row["Prev_Score"]), ticker, float(row["Open"])))

            candidates.sort(key=lambda x: x[0], reverse=True)
            target_tickers = [t for _, t, _ in candidates[:max_positions]]

            # 2. Sell any held stock that dropped out of the Top 3 or fell below 200-day MA
            for ticker in list(positions.keys()):
                if ticker not in target_tickers:
                    df = stock_data[ticker]
                    if date not in df.index:
                        continue
                    open_p = float(df.loc[date, "Open"])
                    pos = positions[ticker]

                    gross_proceeds = pos["shares"] * open_p
                    sell_charges = calculate_nse_delivery_cost(gross_proceeds, side="sell")
                    net_proceeds = gross_proceeds - sell_charges
                    pnl = net_proceeds - pos["entry_cost"]

                    cash += net_proceeds
                    total_charges_paid += sell_charges
                    trades.append({"Date": date.date(), "Ticker": ticker, "PnL": pnl})
                    del positions[ticker]

            # 3. Buy new Top 3 entrants with available cash
            new_buys = [(t, p) for _, t, p in candidates[:max_positions] if t not in positions]
            for ticker, open_p in new_buys:
                slots_left = max_positions - len(positions)
                if slots_left <= 0:
                    break
                budget = cash / slots_left
                qty = int((budget * 0.995) // open_p)  # Buffer for buy charges

                if qty <= 0:
                    continue

                gross_cost = qty * open_p
                buy_charges = calculate_nse_delivery_cost(gross_cost, side="buy")
                total_outflow = gross_cost + buy_charges

                if total_outflow <= cash:
                    cash -= total_outflow
                    total_charges_paid += buy_charges
                    positions[ticker] = {
                        "shares": qty,
                        "entry_cost": total_outflow,
                    }

        # Record daily portfolio value
        holdings_value = 0.0
        for ticker, pos in positions.items():
            df = stock_data[ticker]
            if date in df.index:
                holdings_value += pos["shares"] * float(df.loc[date, "Close"])
            else:
                prior = df.loc[:date, "Close"]
                if not prior.empty:
                    holdings_value += pos["shares"] * float(prior.iloc[-1])

        equity_curve.append(cash + holdings_value)

    # --- Scoreboard Metrics ---
    equity = np.array(equity_curve)
    final_value = equity[-1]
    total_return_pct = ((final_value - initial_capital) / initial_capital) * 100

    running_peak = np.maximum.accumulate(equity)
    drawdowns = (equity - running_peak) / running_peak
    max_drawdown_pct = drawdowns.min() * 100

    bh_returns = [
        ((df["Close"].iloc[-1] - df["Close"].iloc[0]) / df["Close"].iloc[0]) * 100
        for df in stock_data.values()
    ]
    avg_bh_return_pct = float(np.mean(bh_returns))

    total_trades = len(trades)
    wins = sum(1 for t in trades if t["PnL"] > 0)
    win_rate = (wins / total_trades * 100) if total_trades > 0 else 0.0

    print("\n" + "=" * 56)
    print(f" MONTHLY MOMENTUM BACKTEST ({len(stock_data)} Stocks, Top {max_positions} Held)")
    print("=" * 56)
    print(f"Active Period          : {all_dates[0].date()} to {all_dates[-1].date()}")
    print(f"Starting Capital       : ₹{initial_capital:,.2f}")
    print(f"Final Portfolio Value  : ₹{final_value:,.2f}")
    print(f"Strategy Return        : {total_return_pct:+.2f}%")
    print(f"Avg Buy & Hold (12)    : {avg_bh_return_pct:+.2f}%")
    print(f"Max Drawdown           : {max_drawdown_pct:.2f}%")
    print(f"Total Closed Trades    : {total_trades} (Win Rate: {win_rate:.1f}%)")
    print(f"Total NSE Taxes & Fees : ₹{total_charges_paid:,.2f}")
    print("=" * 56)


if __name__ == "__main__":
    run_monthly_momentum_backtest(INDIAN_WATCHLIST, period="5y", initial_capital=100000.0)