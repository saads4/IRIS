"""
Unified daily OHLCV loader.

1. Fresh cache (parquet)
2. The selected provider: Angel One (NSE/BSE) or yfinance (global)
3. Expired cache, if the provider is unreachable

Symbols: Angel One takes RELIANCE, or RELIANCE.NS / RELIANCE.BO to pick the
exchange. yfinance takes AAPL or RELIANCE.NS; a bare symbol it does not know
is retried on NSE.
"""
from __future__ import annotations

import threading
from collections import defaultdict
from datetime import date

import pandas as pd

from app.data.cache import DataCache
from app.data.providers.angelone import fetch_angelone
from app.data.providers.yfinance_provider import fetch_yfinance
from app.utils.logger import get_logger

log = get_logger(__name__)

_cache = DataCache()
_RECENT_TTL_SECONDS = 15 * 60       # ranges that include today keep changing
_locks: defaultdict[tuple, threading.Lock] = defaultdict(threading.Lock)

_EXCHANGE_SUFFIXES = {".NS": "NSE", ".NSE": "NSE", ".BO": "BSE", ".BSE": "BSE"}

# What each provider compares against and pairs with
_MARKETS = {
    "angelone": {
        "benchmark": ("NIFTY50", "NIFTY 50"),
        "companions": ("NIFTY50", "BANKNIFTY"),
        "basket": ["NIFTYBEES", "BANKBEES", "GOLDBEES", "LTGILTBEES"],
        "bond_etf": "LTGILTBEES",
    },
    "yfinance": {
        "benchmark": ("SPY", "SPY"),
        "companions": ("SPY", "QQQ"),
        "basket": ["SPY", "QQQ", "GLD", "TLT", "IEF"],
        "bond_etf": "TLT",
    },
}


def market_defaults(data_provider: str) -> dict:
    return _MARKETS[data_provider]


def split_exchange(ticker: str, default: str) -> tuple[str, str]:
    """'RELIANCE.BO' -> ('RELIANCE', 'BSE'); no known suffix -> (ticker, default)."""
    for suffix, exchange in _EXCHANGE_SUFFIXES.items():
        if ticker.upper().endswith(suffix):
            return ticker[: -len(suffix)], exchange
    return ticker, default


def _fetch(ticker: str, start: str, end: str, provider: str) -> pd.DataFrame:
    if provider == "angelone":
        symbol, exchange = split_exchange(ticker, "NSE")
        return fetch_angelone(symbol, start, end, exchange=exchange)
    symbol, exchange = split_exchange(ticker, "AUTO")
    return fetch_yfinance(symbol, start, end, exchange=exchange)


def load_ohlcv(ticker: str, start: str, end: str, data_provider: str = "angelone") -> pd.DataFrame:
    """
    Return Open/High/Low/Close/Volume indexed by date, with the quote currency
    in `df.attrs["currency"]`. Raises ValueError if no data can be obtained.
    """
    if data_provider not in _MARKETS:
        raise ValueError(f"Unknown data provider: {data_provider}")
    key = f"{ticker.upper()}_{data_provider}"
    ttl = _RECENT_TTL_SECONDS if end >= date.today().isoformat() else None

    # The trader and expert agents ask for the same series at the same time;
    # the lock makes the second one wait for the cache instead of refetching.
    with _locks[(key, start, end)]:
        cached = _cache.get(key, start, end, ttl=ttl)
        if cached is not None and not cached.empty:
            return cached
        try:
            df = _fetch(ticker, start, end, data_provider)
            if df.empty:
                raise ValueError("provider returned no rows")
        except Exception as e:
            stale = _cache.get(key, start, end, allow_stale=True)
            if stale is not None and not stale.empty:
                log.warning(f"[Loader] {data_provider} failed for {ticker} ({e}); using expired cache")
                return stale
            log.warning(f"[Loader] {data_provider} failed for {ticker}: {type(e).__name__}: {e}")
            raise ValueError(f"No price data for '{ticker}' ({start} to {end}) from {data_provider}: {e}") from e
        _cache.put(key, start, end, df)
        return df
