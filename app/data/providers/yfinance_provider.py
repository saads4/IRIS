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

# Known Indian stock exchange suffixes in the original ticker
_INDIAN_EXCHANGES = {"NSE", "BSE"}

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
    """Internal helper: download + normalize one yfinance symbol."""
    import yfinance as yf  # noqa: PLC0415

    df = yf.download(
        yf_symbol,
        start=start,
        end=end,
        interval=interval,
        auto_adjust=True,
        progress=False,
    )

    if df is None or df.empty:
        return pd.DataFrame()

    # Flatten multi-level columns (yfinance >= 0.2 sometimes returns them)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    needed = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
    df = df[needed].copy()
    df.index = pd.to_datetime(df.index)
    df = df.sort_index()
    df.dropna(inplace=True)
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
    try:
        import yfinance  # noqa: F401
    except ImportError:
        raise EnvironmentError(
            "yfinance is not installed. Run: pip install yfinance"
        )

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


def fetch_quote_yfinance(ticker: str, exchange: str = "AUTO") -> dict:
    """
    Fetch the latest available quote data for a symbol from Yahoo Finance.

    Parameters
    ----------
    ticker   : symbol (e.g. RELIANCE, AAPL, SPY)
    exchange : 'NSE', 'BSE', or 'AUTO' (tries smart detection)

    Returns
    -------
    dict with keys: symbol, exchange, ltp, open, high, low, close, volume,
                    provider, yf_symbol
    """
    try:
        import yfinance as yf
    except ImportError:
        raise EnvironmentError(
            "yfinance is not installed. Run: pip install yfinance"
        )

    yf_symbol = _build_yf_symbol(ticker, exchange)
    log.info(f"[yfinance] Fetching quote for {yf_symbol}")

    yf_ticker_obj = yf.Ticker(yf_symbol)
    info = yf_ticker_obj.fast_info

    # fast_info attributes vary by yfinance version — be defensive
    def _get(*attrs: str) -> float:
        for attr in attrs:
            val = getattr(info, attr, None)
            if val is not None:
                try:
                    return float(val)
                except (TypeError, ValueError):
                    pass
        return 0.0

    ltp        = _get("last_price", "regularMarketPrice")
    open_      = _get("open", "regularMarketOpen")
    high       = _get("day_high", "regularMarketDayHigh")
    low        = _get("day_low", "regularMarketDayLow")
    prev_close = _get("previous_close", "regularMarketPreviousClose")

    volume_raw = getattr(info, "last_volume", None) or getattr(info, "regularMarketVolume", None)
    volume: int = int(volume_raw) if volume_raw is not None else 0

    # If yf_symbol failed (AUTO mode), try with .NS suffix
    if ltp == 0 and exchange.upper() == "AUTO" and "." not in ticker:
        ns_sym = f"{ticker}.NS"
        log.info(f"[yfinance] Quote retrying with {ns_sym}")
        yf_ticker_obj2 = yf.Ticker(ns_sym)
        info2 = yf_ticker_obj2.fast_info
        ltp2 = _get.__func__(  # type: ignore[attr-defined]
            *["last_price", "regularMarketPrice"]
        ) if False else 0.0
        # Simple retry
        for attr in ("last_price", "regularMarketPrice"):
            v = getattr(info2, attr, None)
            if v:
                try:
                    ltp2 = float(v)
                    break
                except (TypeError, ValueError):
                    pass
        if ltp2 > 0:
            yf_symbol = ns_sym
            info = info2
            ltp = ltp2
            open_      = _get("open", "regularMarketOpen")
            high       = _get("day_high", "regularMarketDayHigh")
            low        = _get("day_low", "regularMarketDayLow")
            prev_close = _get("previous_close", "regularMarketPreviousClose")

    return {
        "symbol":    ticker,
        "exchange":  exchange,
        "token":     "N/A",   # yfinance has no token concept
        "ltp":       ltp,
        "open":      open_,
        "high":      high,
        "low":       low,
        "close":     prev_close,
        "volume":    volume,
        "provider":  "yfinance",
        "yf_symbol": yf_symbol,
    }
