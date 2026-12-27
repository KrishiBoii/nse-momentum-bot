import pandas as pd

from data import fetch_stock_data

INDIAN_WATCHLIST = [
    "RELIANCE.NS",
    "HDFCBANK.NS",
    "BHARTIARTL.NS",
    "ICICIBANK.NS",
    "SBIN.NS",
    "TCS.NS",
    "BAJFINANCE.NS",
    "LT.NS",
    "SUNPHARMA.NS",
    "INFY.NS",
    "TITAN.NS",
    "ITC.NS",
]


def scan_monthly_momentum(
    tickers: list[str],
    capital: float = 100000.0,
    max_positions: int = 3,
) -> None:
    results = []
    slot_budget = capital / max_positions

    print(
        f"Scanning {len(tickers)} NSE stocks for Monthly Momentum... "
        f"(Capital: ₹{capital:,.0f} | ₹{slot_budget:,.0f}/slot)\n"
    )

    for ticker in tickers:
        try:
            # Fetch 2y so 12-month momentum (252 days) and 200-day SMA have full data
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
            mom_6m = float(latest["Mom_6M"])
            mom_12m = float(latest["Mom_12M"])
            score = float(latest["Mom_Score"])

            above_200 = price > sma_200
            eligible = above_200 and score > 0
            qty = int((slot_budget * 0.995) // price) if eligible else 0

            results.append(
                {
                    "ticker": ticker.replace(".NS", ""),
                    "price": price,
                    "sma_200": sma_200,
                    "above_200": above_200,
                    "mom_6m": mom_6m,
                    "mom_12m": mom_12m,
                    "score": score,
                    "eligible": eligible,
                    "qty": qty,
                }
            )
        except Exception as e:
            print(f"[Skipped {ticker}: {e}]")

    # Rank eligible stocks by highest average 6M+12M momentum score
    eligible_stocks = sorted(
        [r for r in results if r["eligible"]],
        key=lambda x: x["score"],
        reverse=True,
    )
    top_picks = eligible_stocks[:max_positions]
    top_tickers = {r["ticker"] for r in top_picks}

    # --- Print Top 3 Monthly Picks ---
    print("=" * 78)
    print(f" TOP {max_positions} MONTHLY MOMENTUM PICKS (Price > 200-DMA & Positive Score)")
    print("=" * 78)
    if not top_picks:
        print("No stocks passed the 200-DMA + positive momentum filter. Stay in cash.")
    else:
        print(
            f"{'RANK':<5} {'STOCK':<12} {'PRICE (₹)':>10} {'200-DMA':>10} "
            f"{'6M':>8} {'12M':>8} {'SCORE':>8} {'QTY':>6}"
        )
        print("-" * 78)
        for idx, r in enumerate(top_picks, start=1):
            print(
                f"#{idx:<4} {r['ticker']:<12} {r['price']:>10,.2f} {r['sma_200']:>10,.1f} "
                f"{r['mom_6m']:>+7.1f}% {r['mom_12m']:>+7.1f}% {r['score']:>+7.1f}% {r['qty']:>6}"
            )

    # --- Print Full Watchlist Breakdown ---
    print("\nFULL WATCHLIST BREAKDOWN:")
    print(
        f"{'STOCK':<12} {'STATUS':<10} {'PRICE (₹)':>10} {'200-DMA':>10} {'SCORE':>8}"
    )
    print("-" * 55)
    all_sorted = sorted(results, key=lambda x: x["score"], reverse=True)
    for r in all_sorted:
        if r["ticker"] in top_tickers:
            status = "BUY/HOLD"
        elif r["eligible"]:
            status = "WATCH"
        else:
            status = "AVOID"
        print(
            f"{r['ticker']:<12} {status:<10} {r['price']:>10,.2f} "
            f"{r['sma_200']:>10,.1f} {r['score']:>+7.1f}%"
        )


if __name__ == "__main__":
    scan_monthly_momentum(INDIAN_WATCHLIST, capital=100000.0, max_positions=3)