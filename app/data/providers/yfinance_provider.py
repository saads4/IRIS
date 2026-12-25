"""
Yahoo Finance (yfinance) data provider.

Provides OHLCV historical data and real-time quotes for global stocks
(US markets, Indian NSE/BSE via .NS/.BO suffix, global indices, etc.)

Symbol resolution strategy (smart auto-detection):
---------------------------------------------------
1. If ticker already has a dot suffix (.NS, .BO, .BSE) -> use as-is.
2. If ticker is a known Indian index (NIFTY, SENSEX) -> map to ^ symbol.
3. If exchange is explicitly "NSE" -> append .NS.
   If exchange is explicitly "BSE" -> append .BO.
4. If exchange is "AUTO" (no explicit suffix in original ticker):
   - Try the ticker as-is first (covers US stocks like AAPL, SPY, TSLA).
   - If that returns no data, try with .NS (covers bare Indian symbols like RELIANCE).
   - This ensures US tickers work without any suffix.
"""
from __future__ import annotations

import pandas as pd
from app.utils.logger import get_logger

log = get_logger(__name__)

# Indian indices that have special Yahoo Finance symbols
_INDEX_MAP: dict[str, str] = {
    "NIFTY":     "^NSEI",
    "NIFTY50":   "^NSEI",
    "BANKNIFTY": "^NSEBANK",
    "SENSEX":    "^BSESN",
    "NIFTYBANK": "^NSEBANK",
}


def _build_yf_symbol(ticker: str, exchange: str) -> str:
    """
    Build the Yahoo Finance-compatible symbol string.

    exchange="NSE"  -> append .NS
    exchange="BSE"  -> append .BO
    exchange="AUTO" -> return ticker as-is (caller will try fallback with .NS)
    Already-dotted (RELIANCE.NS) -> return as-is
    """
    upper = ticker.upper()

    # Already has a dot suffix — keep as-is
    if "." in ticker:
        return ticker

    # Known Indian benchmark indices
    if upper in _INDEX_MAP:
        return _INDEX_MAP[upper]

    # ^ prefix (index already formatted)
    if ticker.startswith("^"):
        return ticker

    exchange_upper = exchange.upper()
    if exchange_upper == "NSE":
        return f"{ticker}.NS"
    if exchange_upper == "BSE":
        return f"{ticker}.BO"

    # "AUTO" or unrecognised — return as-is; caller does smart fallback
    return ticker


def _download(yf_symbol: str, start: str, end: str, interval: str) -> pd.DataFrame:
    """Download and normalise one symbol. `end` is inclusive."""
    import yfinance as yf

    # Ticker.history is used instead of yf.download because the latter keeps
    # results in module globals and mixes them up between agent threads.
    ticker = yf.Ticker(yf_symbol)
    last_day = (pd.Timestamp(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    try:
        df = ticker.history(start=start, end=last_day, interval=interval, auto_adjust=True)
    except AttributeError:
        return pd.DataFrame()       # yfinance's own failure mode for unknown symbols
    if df is None or df.empty:
        return pd.DataFrame()

    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna().sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    df.index.name = "Date"
    df.attrs["currency"] = (ticker.history_metadata or {}).get("currency") or "USD"
    return df


def fetch_yfinance(
    ticker: str,
    start: str,
    end: str,
    exchange: str = "AUTO",
    interval: str = "1d",
) -> pd.DataFrame:
    """
    Fetch historical OHLCV data from Yahoo Finance via yfinance.

    Parameters
    ----------
    ticker   : Trading symbol.
               - Indian NSE: bare symbol (RELIANCE) or RELIANCE.NS
               - Indian BSE: RELIANCE.BO
               - US stocks : AAPL, SPY, TSLA (no suffix)
               - Indices   : ^NSEI, ^BSESN, or NIFTY, SENSEX
    start    : 'YYYY-MM-DD'
    end      : 'YYYY-MM-DD'
    exchange : 'NSE', 'BSE', or 'AUTO' (smart detection — default)
    interval : yfinance interval: '1d', '1wk', '1mo', '1h', '5m', etc.

    Returns
    -------
    DataFrame with columns [Open, High, Low, Close, Volume], DatetimeIndex
    """
    yf_symbol = _build_yf_symbol(ticker, exchange)
    log.info(f"[yfinance] Fetching {yf_symbol} ({start} -> {end})")

    df = _download(yf_symbol, start, end, interval)

    # Smart fallback for AUTO exchange: if bare ticker failed and it's a
    # plausible Indian stock (no digit start, short name) try .NS suffix
    if df.empty and exchange.upper() == "AUTO" and "." not in ticker and not ticker.startswith("^"):
        ns_symbol = f"{ticker}.NS"
        log.info(f"[yfinance] Retrying as {ns_symbol} (NSE fallback)")
        df = _download(ns_symbol, start, end, interval)
        if not df.empty:
            yf_symbol = ns_symbol

    if df.empty:
        raise ValueError(
            f"yfinance returned no data for '{yf_symbol}' "
            f"({start} -> {end}). "
            "For Indian stocks use bare symbol (RELIANCE) or add .NS/.BO suffix. "
            "For US stocks use bare symbol (AAPL, SPY)."
        )

    log.info(f"[yfinance] Got {len(df)} rows for {yf_symbol}")
    return df


def _quote(yf_symbol: str) -> dict | None:
    import yfinance as yf

    try:
        info = yf.Ticker(yf_symbol).fast_info
        price = info.last_price
    except Exception:
        return None                 # fast_info raises assorted errors for unknown symbols
    if not price:
        return None
    return {
        "ltp": float(price),
        "open": float(info.open or 0),
        "high": float(info.day_high or 0),
        "low": float(info.day_low or 0),
        "close": float(info.previous_close or 0),
        "volume": int(info.last_volume or 0),
        "currency": info.currency,
    }


def fetch_quote_yfinance(ticker: str, exchange: str = "AUTO") -> dict:
    """Latest quote. With exchange="AUTO", an unknown bare symbol is retried on NSE."""
    symbol = _build_yf_symbol(ticker, exchange)
    candidates = [symbol]
    if exchange.upper() == "AUTO" and symbol == ticker and "." not in ticker and not ticker.startswith("^"):
        candidates.append(f"{ticker}.NS")
    for candidate in candidates:
        if quote := _quote(candidate):
            return {"symbol": ticker, "exchange": exchange, "provider": "yfinance",
                    "yf_symbol": candidate, **quote}
    raise ValueError(f"No quote found for '{ticker}'")


def search_yfinance(query: str, limit: int = 20) -> list[dict]:
    import yfinance as yf

    return [
        {"symbol": q["symbol"], "exchange": q.get("exchDisp") or q.get("exchange", ""),
         "name": q.get("longname") or q.get("shortname") or q["symbol"]}
        for q in yf.Search(query, max_results=limit, news_count=0).quotes if q.get("symbol")
    ]
