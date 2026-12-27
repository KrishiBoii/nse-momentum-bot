# NSE Monthly Momentum Trading Engine

A Python research, backtesting, and paper-trading engine for Indian NSE stocks. Designed for manual execution to stay compliant with SEBI's retail algo trading framework.

## Strategy
- **Universe:** Top 12 liquid NSE Nifty 50 stocks (`yfinance`).
- **Trend Filter:** Price must be above its 200-day Simple Moving Average (200-DMA).
- **Ranking:** Average of 6-month (126d) and 12-month (252d) price momentum.
- **Rebalancing:** Monthly (top 3 equal-weighted slots).
- **Cost Model:** Includes realistic NSE equity delivery charges (STT, NSE txn fee, SEBI fee, stamp duty, GST, and CDSL DP charges).

## 5-Year Backtest Results (`portfolio.py`)
- **Strategy Return:** +76.23% (vs. +58.98% equal-weight Buy & Hold)
- **Max Drawdown:** -17.30%
- **Closed Trades:** 34 (58.8% Win Rate)
- **Total NSE Taxes & Fees:** ₹4,326.64

## Project Structure
- `data.py` — Fetches split/dividend-adjusted daily OHLCV data.
- `strategy.py` — Moving average signals and position sizing logic.
- `main.py` — Single-stock backtester with NSE delivery cost model.
- `portfolio.py` — Multi-stock monthly momentum portfolio backtester.
- `scanner.py` — Live scanner that outputs the Top 3 monthly NSE picks.
- `paper_trade.py` — Logs Top 3 picks to `trades.csv` and tracks live P&L.

## Usage
```bash
pip install -r requirements.txt

# Run the 5-year portfolio backtest
python portfolio.py

# Scan for this month's Top 3 NSE picks
python scanner.py

# Log paper trades & check live P&L
python paper_trade.py log
python paper_trade.py status
```