"""
Disk-based Parquet cache with TTL for OHLCV data.
Provides: DataCache
"""
from __future__ import annotations
import re
import time
from pathlib import Path
from typing import Optional
import pandas as pd
from app.utils.logger import get_logger

log = get_logger(__name__)

_DEFAULT_CACHE_DIR = Path(__file__).parent / "cache"
_DEFAULT_TTL_SECONDS = 86_400  # 24 hours


class DataCache:
    """
    Simple file-based Parquet cache for OHLCV DataFrames.

    Usage
    -----
    cache = DataCache()
    df = cache.get("AAPL", "2020-01-01", "2023-12-31")
    if df is None:
        df = fetch_from_provider(...)
        cache.put("AAPL", "2020-01-01", "2023-12-31", df)
    """

    def __init__(
        self,
        cache_dir: Path | str | None = None,
        ttl_seconds: int = _DEFAULT_TTL_SECONDS,
    ):
        self.cache_dir = Path(cache_dir) if cache_dir else _DEFAULT_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl_seconds

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _key_path(self, ticker: str, start: str, end: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9.&=^_-]", "_", ticker)
        return self.cache_dir / f"{safe}_{start}_{end}.parquet"

    def _meta_path(self, key_path: Path) -> Path:
        return key_path.with_suffix(".meta")

    def _is_fresh(self, key_path: Path, ttl: float) -> bool:
        meta = self._meta_path(key_path)
        if not meta.exists():
            return False
        try:
            written_at = float(meta.read_text())
            return (time.time() - written_at) < ttl
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def get(
        self, ticker: str, start: str, end: str,
        *, ttl: float | None = None, allow_stale: bool = False,
    ) -> Optional[pd.DataFrame]:
        """Return the cached DataFrame, or None if missing or (unless allowed) expired."""
        kp = self._key_path(ticker, start, end)
        if not kp.exists():
            return None
        if not allow_stale and not self._is_fresh(kp, self.ttl if ttl is None else ttl):
            log.debug(f"[Cache] Stale: {kp.name}")
            return None
        try:
            df = pd.read_parquet(kp)
            log.info(f"[Cache] Hit: {ticker} {start} -> {end} ({len(df)} bars)")
            return df
        except Exception as e:
            log.warning(f"[Cache] Read error for {kp}: {e}")
            return None

    def put(
        self, ticker: str, start: str, end: str, df: pd.DataFrame
    ) -> None:
        """Store a DataFrame in the cache."""
        kp = self._key_path(ticker, start, end)
        try:
            df.to_parquet(kp)
            self._meta_path(kp).write_text(str(time.time()))
            log.info(f"[Cache] Stored: {ticker} {start} -> {end} ({len(df)} bars)")
        except Exception as e:
            log.warning(f"[Cache] Write error for {kp}: {e}")
