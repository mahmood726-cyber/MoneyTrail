"""Download stock price data from Yahoo Finance for MoneyTrail project."""

import io, sys, platform as _platform

# Windows fixes
if sys.platform == "win32":
    try:
        _platform._wmi_query = lambda *a, **k: ("10.0.26100", "1", "Multiprocessor Free", 0, 0)
    except Exception:
        pass

if "pytest" not in sys.modules and hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import os
from pathlib import Path

import yfinance as yf
import pandas as pd

from config import SPONSORS, BENCHMARK_TICKER

# Build full ticker list from config
_all = [s["ticker"] for s in SPONSORS if s.get("ticker")]
_all.append(BENCHMARK_TICKER)
TICKERS = list(dict.fromkeys(_all))  # deduplicate, preserve order

START_DATE = "2000-01-01"
END_DATE = "2026-03-31"
OUT_DIR = Path(__file__).parent / "data" / "stocks"


def download_and_save(ticker: str):
    """Download historical stock data and save to CSV."""
    print(f"Downloading {ticker} ({START_DATE} to {END_DATE})...")
    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(start=START_DATE, end=END_DATE, auto_adjust=True)

        if hist.empty:
            print(f"  WARNING: No data returned for {ticker}")
            return False

        hist = hist.reset_index()
        hist = hist.rename(columns={"Date": "date", "Close": "close", "Volume": "volume"})
        hist["date"] = pd.to_datetime(hist["date"]).dt.tz_localize(None)
        df = hist[["date", "close", "volume"]]

        out_path = OUT_DIR / f"{ticker}.csv"
        df.to_csv(out_path, index=False)
        print(f"  Saved {len(df)} rows to {out_path}")
        return True
    except Exception as e:
        print(f"  ERROR downloading {ticker}: {e}")
        return False


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {OUT_DIR}")
    print(f"Tickers: {TICKERS}")
    print(f"Date range: {START_DATE} to {END_DATE}")
    print()

    # Skip already-downloaded tickers
    existing = set(f.replace(".csv", "") for f in os.listdir(OUT_DIR) if f.endswith(".csv"))
    to_download = [t for t in TICKERS if t not in existing]
    print(f"Already downloaded: {sorted(existing)}")
    print(f"Need to download: {to_download}")
    print()

    results = {}
    for ticker in to_download:
        ok = download_and_save(ticker)
        results[ticker] = ok
        print()

    for ticker in existing:
        results[ticker] = True

    print("=" * 50)
    print("Download Summary:")
    for ticker, ok in results.items():
        status = "OK" if ok else "FAILED"
        print(f"  {ticker}: {status}")


if __name__ == "__main__":
    main()
