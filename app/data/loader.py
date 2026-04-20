"""
Unified OHLCV loader.

Provider priority (default / angelone mode):
1. Cache (parquet, TTL=24h)
2. Angel One SmartAPI (NSE/BSE — primary for Indian markets)
3. Stooq (global fallback via pandas_datareader)
4. Last stale cache copy

yfinance mode:
1. Cache (parquet, TTL=24h)
2. yfinance (global, US, Indian NSE via .NS auto-detection)
3. Stooq (secondary fallback)
4. Last stale cache copy

Symbol convention:
  Angel One : bare symbol (RELIANCE) or with exchange suffix (.NS / .BSE)
  yfinance  : bare symbol for US (AAPL, SPY) OR bare for Indian with
              auto .NS detection (RELIANCE -> RELIANCE.NS)
              OR explicit suffix (RELIANCE.NS)
"""
from __future__ import annotations
import pandas as pd
from app.utils.logger import get_logger
from app.data.cache import DataCache

log = get_logger(__name__)

_cache = DataCache()


def _strip_suffix(ticker: str) -> tuple[str, str]:
    """
    Parse explicit exchange suffix:
      'RELIANCE.NS'  -> ('RELIANCE', 'NSE')
      'RELIANCE.BO'  -> ('RELIANCE', 'BSE')
      'RELIANCE.BSE' -> ('RELIANCE', 'BSE')
      'RELIANCE'     -> ('RELIANCE', 'NSE')   # default for Angel One

    Used only for Angel One where the default exchange is NSE.
    yfinance uses AUTO exchange detection instead.
    """
    upper = ticker.upper()
    if upper.endswith(".BO"):
        return ticker[:-3], "BSE"
    if upper.endswith(".BSE"):
        return ticker[:-4], "BSE"
    if upper.endswith(".NS") or upper.endswith(".NSE"):
        return ticker.rsplit(".", 1)[0], "NSE"
    return ticker, "NSE"   # Angel One default: NSE


def _fetch_angelone(ticker: str, start: str, end: str) -> pd.DataFrame:
    """Try Angel One SmartAPI (Indian markets only)."""
    try:
        from app.data.providers.angelone import fetch_angelone
        symbol, exchange = _strip_suffix(ticker)
        log.info(f"[Loader] Trying Angel One: {symbol} ({exchange}) {start} -> {end}")
        df = fetch_angelone(symbol, start, end, exchange=exchange)
        if not df.empty:
            return df
    except EnvironmentError as e:
        log.warning(f"[Loader] Angel One not configured: {e}")
    except Exception as e:
        log.warning(f"[Loader] Angel One failed for {ticker}: {e}")
    return pd.DataFrame()


def _fetch_yfinance(ticker: str, start: str, end: str) -> pd.DataFrame:
    """
    Fetch via Yahoo Finance (yfinance library).

    Passes exchange="AUTO" so the provider does smart detection:
    - Tries ticker as-is first (works for US symbols like AAPL, SPY).
    - Falls back to ticker.NS if no data returned (works for RELIANCE, INFY).
    - Explicit .NS / .BO suffixes in the ticker are respected as-is.
    """
    try:
        from app.data.providers.yfinance_provider import fetch_yfinance

        # Determine exchange hint:
        # If ticker has an explicit exchange suffix, honour it.
        # Otherwise use AUTO so the provider tries bare ticker first.
        upper = ticker.upper()
        if upper.endswith(".NS") or upper.endswith(".NSE"):
            exchange = "NSE"
            symbol = ticker.rsplit(".", 1)[0]
        elif upper.endswith(".BO") or upper.endswith(".BSE"):
            exchange = "BSE"
            symbol = ticker.rsplit(".", 1)[0]
        else:
            exchange = "AUTO"
            symbol = ticker

        log.info(f"[Loader] Trying yfinance: {ticker} {start} -> {end}")
        df = fetch_yfinance(symbol, start, end, exchange=exchange)
        if not df.empty:
            return df
    except EnvironmentError as e:
        log.warning(f"[Loader] yfinance not installed: {e}")
    except Exception as e:
        log.warning(f"[Loader] yfinance failed for {ticker}: {e}")
    return pd.DataFrame()


def _fetch_stooq(ticker: str, start: str, end: str) -> pd.DataFrame:
    """Fallback: stooq via pandas_datareader (works for US/global tickers)."""
    try:
        from pandas_datareader import data as pdr
        log.info(f"[Loader] Trying stooq: {ticker} {start} -> {end}")
        df = pdr.DataReader(ticker, "stooq", start=start, end=end)
        if df.empty:
            raise ValueError("stooq returned empty data")
        df = df.sort_index()
        df.index = pd.to_datetime(df.index)
        df = df[["Open", "High", "Low", "Close", "Volume"]]
        return df
    except Exception as e:
        log.warning(f"[Loader] stooq failed for {ticker}: {e}")
        return pd.DataFrame()


def load_ohlcv(
    ticker: str,
    start: str,
    end: str,
    data_provider: str = "angelone",
) -> pd.DataFrame:
    """
    Load OHLCV data for any ticker, routing to the correct data provider.

    Flow (angelone mode — default)
    --------------------------------
    1. Check disk cache (parquet, 24-hour TTL)
    2. Try Angel One SmartAPI  (Indian NSE/BSE symbols)
    3. Try stooq               (global fallback)
    4. Return stale cache if everything else fails

    Flow (yfinance mode)
    --------------------------------
    1. Check disk cache (parquet, 24-hour TTL)
    2. Try yfinance      (US stocks, Indian .NS, global indices)
    3. Try stooq         (secondary fallback)
    4. Return stale cache if everything else fails

    Parameters
    ----------
    ticker        : Symbol. Examples:
                    Angel One mode: RELIANCE, INFY, RELIANCE.NS
                    yfinance mode : AAPL, SPY, RELIANCE, RELIANCE.NS
    start         : 'YYYY-MM-DD'
    end           : 'YYYY-MM-DD'
    data_provider : "angelone" (default) or "yfinance"
    """
    provider = (data_provider or "angelone").lower().strip()

    # ── 1. Cache hit ────────────────────────────────────────────────────────
    cache_key = f"{ticker.upper()}_{provider}"
    cached = _cache.get(cache_key, start, end)
    if cached is not None and not cached.empty:
        log.info(f"[Loader] Cache hit for {ticker} ({provider})")
        return cached

    # ── 2. Primary provider ─────────────────────────────────────────────────
    if provider == "yfinance":
        df = _fetch_yfinance(ticker, start, end)
    else:
        df = _fetch_angelone(ticker, start, end)

    if not df.empty:
        _try_cache_put(cache_key, start, end, df)
        return df

    # ── 3. Stooq fallback (both modes) ─────────────────────────────────────
    df = _fetch_stooq(ticker, start, end)
    if not df.empty:
        _try_cache_put(cache_key, start, end, df)
        return df

    # ── 4. Stale cache ──────────────────────────────────────────────────────
    stale = _cache.get(cache_key, start, end)
    if stale is not None and not stale.empty:
        log.warning(f"[Loader] Using stale cache for {ticker}")
        return stale

    raise ValueError(
        f"No OHLCV data found for '{ticker}' ({start} -> {end}) "
        f"using provider '{provider}'. "
        f"Angel One: check credentials and NSE/BSE symbol. "
        f"yfinance: use bare symbol for US stocks (AAPL) or bare symbol for "
        f"Indian stocks (RELIANCE gets auto-suffixed to RELIANCE.NS)."
    )


def _try_cache_put(key: str, start: str, end: str, df: pd.DataFrame) -> None:
    """Write to cache, silently ignoring errors (e.g. missing pyarrow)."""
    try:
        _cache.put(key, start, end, df)
    except Exception as e:
        log.debug(f"[Loader] Cache write skipped: {e}")
