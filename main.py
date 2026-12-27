import numpy as np
import pandas as pd

from data import fetch_stock_data
from strategy import add_signals, calculate_position_size


def calculate_nse_delivery_cost(
    trade_value: float,
    side: str,
    brokerage: float = 0.0,
    dp_charge: float = 15.34,  # Typical CDSL + broker DP charge (incl. GST) on sells
) -> float:
    """Calculate realistic Indian NSE equity delivery statutory charges."""
    if trade_value <= 0:
        return 0.0

    stt = trade_value * 0.001               # 0.1% on both buy & sell
    nse_txn = trade_value * 0.0000307       # 0.00307% NSE transaction fee
    sebi_fee = trade_value * 0.000001       # ₹10 per crore
    gst = 0.18 * (brokerage + nse_txn + sebi_fee)
    stamp_duty = trade_value * 0.00015 if side == "buy" else 0.0
    dp = dp_charge if side == "sell" else 0.0

    return brokerage + stt + nse_txn + sebi_fee + gst + stamp_duty + dp


def run_backtest(
    ticker: str = "SBIN.NS",
    period: str = "5y",
    initial_capital: float = 100000.0,
    trailing_stop_pct: float = 0.10,
    risk_per_trade_pct: float = 0.05,
) -> None:
    df = fetch_stock_data(ticker, period=period)
    df = add_signals(df)

    cash = initial_capital
    shares = 0
    entry_price = 0.0
    entry_cost = 0.0
    stop_price = 0.0
    prev_signal = 0
    total_charges_paid = 0.0

    equity_curve = []
    trades = []

    for date, row in df.iterrows():
        open_p = float(row["Open"])
        low_p = float(row["Low"])
        close_p = float(row["Close"])
        pos_signal = int(row["Position"])

        # 1. If holding shares, check trailing stop first, then trend exit
        if shares > 0:
            if low_p <= stop_price:
                exit_price = stop_price
                gross_proceeds = shares * exit_price
                sell_charges = calculate_nse_delivery_cost(gross_proceeds, side="sell")
                net_proceeds = gross_proceeds - sell_charges
                pnl = net_proceeds - entry_cost

                cash += net_proceeds
                total_charges_paid += sell_charges
                trades.append({"Date": date.date(), "Reason": "TRAILING STOP", "PnL": pnl})
                shares = 0
            elif pos_signal == 0:
                exit_price = open_p
                gross_proceeds = shares * exit_price
                sell_charges = calculate_nse_delivery_cost(gross_proceeds, side="sell")
                net_proceeds = gross_proceeds - sell_charges
                pnl = net_proceeds - entry_cost

                cash += net_proceeds
                total_charges_paid += sell_charges
                trades.append({"Date": date.date(), "Reason": "SIGNAL EXIT", "PnL": pnl})
                shares = 0
            else:
                new_stop = close_p * (1 - trailing_stop_pct)
                if new_stop > stop_price:
                    stop_price = new_stop

        # 2. Enter only on a FRESH crossover (0 -> 1)
        fresh_buy = pos_signal == 1 and prev_signal == 0
        if shares == 0 and fresh_buy:
            qty = calculate_position_size(
                capital=cash,
                entry_price=open_p,
                stop_loss_pct=trailing_stop_pct,
                risk_per_trade_pct=risk_per_trade_pct,
            )
            gross_cost = qty * open_p
            buy_charges = calculate_nse_delivery_cost(gross_cost, side="buy")
            total_buy_outflow = gross_cost + buy_charges

            if qty > 0 and total_buy_outflow <= cash:
                cash -= total_buy_outflow
                total_charges_paid += buy_charges
                shares = qty
                entry_price = open_p
                entry_cost = total_buy_outflow
                stop_price = entry_price * (1 - trailing_stop_pct)

        prev_signal = pos_signal
        equity_curve.append(cash + shares * close_p)

    # Close any open position on the final day
    if shares > 0:
        final_close = float(df["Close"].iloc[-1])
        gross_proceeds = shares * final_close
        sell_charges = calculate_nse_delivery_cost(gross_proceeds, side="sell")
        net_proceeds = gross_proceeds - sell_charges
        pnl = net_proceeds - entry_cost

        cash += net_proceeds
        total_charges_paid += sell_charges
        trades.append({"Date": df.index[-1].date(), "Reason": "END", "PnL": pnl})
        shares = 0

    # --- Scoreboard Metrics ---
    equity = np.array(equity_curve)
    final_value = equity[-1]
    total_return_pct = ((final_value - initial_capital) / initial_capital) * 100

    running_peak = np.maximum.accumulate(equity)
    drawdowns = (equity - running_peak) / running_peak
    max_drawdown_pct = drawdowns.min() * 100

    bh_return_pct = ((df["Close"].iloc[-1] - df["Close"].iloc[0]) / df["Close"].iloc[0]) * 100

    total_trades = len(trades)
    wins = sum(1 for t in trades if t["PnL"] > 0)
    win_rate = (wins / total_trades * 100) if total_trades > 0 else 0.0

    # --- Print Scoreboard ---
    print("=" * 48)
    print(f" NSE BACKTEST SCOREBOARD: {ticker} ({period})")
    print("=" * 48)
    print(f"Starting Capital  : ₹{initial_capital:,.2f}")
    print(f"Final Value       : ₹{final_value:,.2f}")
    print(f"Strategy Return   : {total_return_pct:+.2f}%")
    print(f"Buy & Hold Return : {bh_return_pct:+.2f}%")
    print(f"Max Drawdown      : {max_drawdown_pct:.2f}%")
    print(f"Total Trades      : {total_trades} (Win Rate: {win_rate:.1f}%)")
    print(f"NSE Taxes & Fees  : ₹{total_charges_paid:,.2f}")
    print("=" * 48)


if __name__ == "__main__":
    run_backtest(ticker="SBIN.NS", period="5y")