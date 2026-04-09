# collect_stocks.py
"""Collect stock price data from Yahoo Finance for pharma sponsors."""

import os
from pathlib import Path
from datetime import timedelta
import pandas as pd

DATA_DIR = Path(__file__).parent / "data" / "stocks"


def download_stock_prices(ticker: str, event_dates: list, window_days: int = 90):
    """Download stock prices around event dates via yfinance.
    Returns DataFrame with date, close, volume columns.
    """
    import yfinance as yf

    if not event_dates:
        return pd.DataFrame(columns=["date", "close", "volume"])

    # Find overall date range needed
    all_dates = pd.to_datetime(event_dates)
    start = (all_dates.min() - timedelta(days=window_days + 30)).strftime("%Y-%m-%d")
    end = (all_dates.max() + timedelta(days=window_days + 10)).strftime("%Y-%m-%d")

    print(f"  Downloading {ticker} prices from {start} to {end}...")
    stock = yf.Ticker(ticker)
    hist = stock.history(start=start, end=end, auto_adjust=True)

    if hist.empty:
        return pd.DataFrame(columns=["date", "close", "volume"])

    hist = hist.reset_index()
    hist = hist.rename(columns={"Date": "date", "Close": "close", "Volume": "volume"})
    hist["date"] = pd.to_datetime(hist["date"]).dt.tz_localize(None)

    return hist[["date", "close", "volume"]]


def save_stock_data(df: pd.DataFrame, ticker: str):
    """Save stock data to CSV."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / f"{ticker}.csv"
    df.to_csv(path, index=False)
    print(f"  Saved {len(df)} price rows to {path}")
    return path
