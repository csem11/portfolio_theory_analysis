"""
Download current S&P 500 constituents from Wikipedia and backfill daily prices via yfinance.
"""

from __future__ import annotations

import io
import random
import sys
import time
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
# Wikipedia asks for a descriptive User-Agent for automated requests.
HTTP_HEADERS = {
    "User-Agent": "portfolio_theory_analysis/1.0 (research; Python requests)",
    "Accept-Language": "en-US,en;q=0.9",
}
DEFAULT_PERIOD = "5y"
DEFAULT_MIN_DELAY = 0.4
DEFAULT_MAX_DELAY = 1.2
DEFAULT_SP500_SYMBOL = "^GSPC"


def with_return_column(price_data: pd.DataFrame) -> pd.DataFrame:
    """
    Ensure a Return column exists using close-to-close percent returns.
    """
    if "Close" not in price_data.columns:
        raise ValueError("Price data must include a 'Close' column to calculate returns.")

    enriched = price_data.copy()
    enriched["Return"] = enriched["Close"].pct_change()
    return enriched


def wikipedia_symbol_to_yahoo(symbol: str) -> str:
    """Wikipedia uses dots (e.g. BRK.B); Yahoo Finance uses hyphens (BRK-B)."""
    return str(symbol).strip().replace(".", "-")


def fetch_sp500_constituents() -> pd.DataFrame:
    """
    Retrieve the current S&P 500 constituent list from Wikipedia.

    Returns a DataFrame with at least Symbol and Security columns.
    """
    print(f"Fetching S&P 500 table from Wikipedia: {WIKI_URL}", flush=True)
    response = requests.get(WIKI_URL, headers=HTTP_HEADERS, timeout=60)
    response.raise_for_status()
    tables = pd.read_html(io.StringIO(response.text))
    if not tables:
        raise RuntimeError("No tables found on Wikipedia page.")

    df = tables[0]
    if "Symbol" not in df.columns:
        raise RuntimeError(
            f"Unexpected table columns: {list(df.columns)}. Wikipedia layout may have changed."
        )

    df = df.copy()
    df["YahooSymbol"] = df["Symbol"].map(wikipedia_symbol_to_yahoo)
    print(f"Loaded {len(df)} constituents.", flush=True)
    return df


def download_historical_prices(
    tickers: list[str],
    out_dir: Path,
    *,
    period: str = DEFAULT_PERIOD,
    min_delay_sec: float = DEFAULT_MIN_DELAY,
    max_delay_sec: float = DEFAULT_MAX_DELAY,
) -> None:
    """
    Download daily OHLCV history for each ticker with yfinance and save CSVs.

    Randomized delay between requests reduces the chance of Yahoo throttling.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    total = len(tickers)
    failures: list[tuple[str, str]] = []

    for i, ticker in enumerate(tickers, start=1):
        path = out_dir / f"{ticker}.csv"
        print(f"[{i}/{total}] {ticker} ...", end=" ", flush=True)
        try:
            stock = yf.Ticker(ticker)
            hist = stock.history(period=period, interval="1d", auto_adjust=True)
            if hist is None or hist.empty:
                msg = "no data returned"
                print(f"SKIP ({msg})", flush=True)
                failures.append((ticker, msg))
                continue
            hist = with_return_column(hist)
            hist.to_csv(path)
            rows = len(hist)
            start_d = hist.index.min().date()
            end_d = hist.index.max().date()
            print(f"OK ({rows} rows, {start_d} → {end_d}) → {path.name}", flush=True)
        except Exception as exc:
            err = str(exc)
            print(f"FAIL ({err})", flush=True)
            failures.append((ticker, err))

        if i < total:
            delay = random.uniform(min_delay_sec, max_delay_sec)
            time.sleep(delay)

    if failures:
        print("\nCompleted with issues:", flush=True)
        for sym, reason in failures:
            print(f"  {sym}: {reason}", flush=True)
        print(f"\nFailed or empty: {len(failures)} / {total}", flush=True)
    else:
        print(f"\nFinished successfully: {total} tickers written under {out_dir}", flush=True)


def backfill_returns_for_existing_prices(prices_dir: Path) -> None:
    """
    One-time/idempotent loop to add or refresh Return for existing ticker CSVs.
    """
    if not prices_dir.is_dir():
        print(f"Price directory not found, skipping return backfill: {prices_dir}", flush=True)
        return

    paths = sorted(prices_dir.glob("*.csv"))
    if not paths:
        print(f"No price CSVs found under {prices_dir}", flush=True)
        return

    print(f"Backfilling Return column for {len(paths)} existing files ...", flush=True)
    failures: list[tuple[str, str]] = []

    for i, path in enumerate(paths, start=1):
        ticker = path.stem
        try:
            df = pd.read_csv(path, index_col="Date", parse_dates=["Date"])
            df.sort_index(inplace=True)
            df = with_return_column(df)
            df.to_csv(path)
            print(f"[{i}/{len(paths)}] {ticker}: OK", flush=True)
        except Exception as exc:
            err = str(exc)
            print(f"[{i}/{len(paths)}] {ticker}: FAIL ({err})", flush=True)
            failures.append((ticker, err))

    if failures:
        print("\nReturn backfill completed with issues:", flush=True)
        for sym, reason in failures:
            print(f"  {sym}: {reason}", flush=True)
    else:
        print("\nReturn backfill completed successfully.", flush=True)


def download_sp500_index_data(
    out_path: Path,
    *,
    symbol: str = DEFAULT_SP500_SYMBOL,
    period: str = DEFAULT_PERIOD,
) -> None:
    """
    Download S&P 500 index daily prices and compute close-to-close returns.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    print(
        f"Downloading S&P 500 index data for {symbol} (period={period!r}) ...",
        flush=True,
    )
    hist = yf.Ticker(symbol).history(period=period, interval="1d", auto_adjust=True)
    if hist is None or hist.empty:
        raise RuntimeError(f"No data returned for index symbol {symbol}.")

    hist = with_return_column(hist)
    hist.to_csv(out_path)
    print(
        f"Saved S&P 500 index data ({len(hist)} rows) to {out_path}",
        flush=True,
    )


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    sp500_index_path = data_dir / "sp500_index_daily.csv"
    download_sp500_index_data(sp500_index_path, symbol=DEFAULT_SP500_SYMBOL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr, flush=True)
        sys.exit(130)
