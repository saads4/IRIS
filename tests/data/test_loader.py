"""Loader: caching, fallbacks and provider quirks."""
import threading
import time

import httpx
import pandas as pd
import pytest

from app.data import loader
from app.data.cache import DataCache
from app.data.providers import angelone
from tests.conftest import make_prices


@pytest.fixture
def cache(monkeypatch, tmp_path):
    cache = DataCache(tmp_path)
    monkeypatch.setattr(loader, "_cache", cache)
    return cache


def test_raises_when_provider_fails(monkeypatch, cache):
    monkeypatch.setattr(loader, "fetch_yfinance", lambda *a, **k: pd.DataFrame())
    with pytest.raises(ValueError, match="No price data for 'TEST'"):
        loader.load_ohlcv("TEST", "2020-01-01", "2020-01-10", "yfinance")


def test_expired_cache_is_used_when_provider_fails(monkeypatch, cache):
    cache.put("AAPL_yfinance", "2023-01-01", "2023-02-01", make_prices([1, 2, 3]))
    cache.ttl = -1
    monkeypatch.setattr(loader, "fetch_yfinance", lambda *a, **k: pd.DataFrame())
    assert loader.load_ohlcv("AAPL", "2023-01-01", "2023-02-01", "yfinance")["Close"].tolist() == [1, 2, 3]


def test_concurrent_requests_fetch_once_and_keep_currency(monkeypatch, cache):
    calls = []

    def fetch(*args, **kwargs):
        calls.append(1)
        time.sleep(0.1)
        df = make_prices([1, 2, 3])
        df.attrs["currency"] = "INR"
        return df

    monkeypatch.setattr(loader, "fetch_yfinance", fetch)
    results = []
    threads = [threading.Thread(target=lambda: results.append(
        loader.load_ohlcv("X", "2023-01-01", "2023-02-01", "yfinance"))) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(calls) == 1
    assert {df.attrs["currency"] for df in results} == {"INR"}


def test_cache_key_cannot_leave_cache_directory(cache):
    assert cache._key_path("../../evil", "a", "b").resolve().parent == cache.cache_dir.resolve()


def test_exchange_suffix():
    assert loader.split_exchange("RELIANCE.BO", "NSE") == ("RELIANCE", "BSE")
    assert loader.split_exchange("BRK.B", "AUTO") == ("BRK.B", "AUTO")


# ── Angel One ───────────────────────────────────────────────────────────────

@pytest.fixture
def angel(monkeypatch):
    client = angelone.AngelOneClient()
    client.api_key = client.client_id = client.password = "x"
    client.totp_secret = "JBSWY3DPEHPK3PXP"
    client._build_symbol_map([
        {"exch_seg": "NSE", "symbol": "RELIANCE-EQ", "token": "2885"},
        {"exch_seg": "NSE", "symbol": "RELIANCE-BL", "token": "999"},
        {"exch_seg": "NSE", "symbol": "BAJAJ-AUTO-EQ", "token": "16669"},
        {"exch_seg": "NSE", "symbol": "Nifty 50", "token": "99926000"},
        {"exch_seg": "BSE", "symbol": "ONLYBSE", "token": "5"},
        {"exch_seg": "NFO", "symbol": "RELIANCE24JANFUT", "token": "7"},
    ])
    monkeypatch.setattr(angelone, "_client", client)
    return client


def test_angelone_symbol_resolution(angel):
    assert angel.resolve_token("RELIANCE") == ("NSE", "2885")
    assert angel.resolve_token("BAJAJ-AUTO") == ("NSE", "16669")
    assert angel.resolve_token("NIFTY50") == ("NSE", "99926000")
    assert angel.resolve_token("ONLYBSE") == ("BSE", "5")       # exchange follows the token
    with pytest.raises(ValueError, match="Indian markets only"):
        angel.resolve_token("AAPL")
    assert angel.search("RELI") == [
        {"symbol": "RELIANCE", "exchange": "NSE", "token": "2885"},
        {"symbol": "RELIANCE-BL", "exchange": "NSE", "token": "999"},
    ]


def test_angelone_logs_in_and_splits_long_ranges(monkeypatch, angel):
    requests = []

    def post(url, json, headers, timeout):
        requests.append((url, json))
        if url == angelone._LOGIN_URL:
            body = {"status": True, "data": {"jwtToken": "jwt"}}
        else:
            assert headers["Authorization"] == "Bearer jwt"
            day = json["fromdate"][:10]
            body = {"status": True, "data": [[f"{day}T00:00:00+05:30", 1, 2, 0.5, 1.5, 100]]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(angelone.httpx, "post", post)
    df = angelone.fetch_angelone("RELIANCE", "2015-01-01", "2024-12-31")
    assert [u for u, _ in requests].count(angelone._LOGIN_URL) == 1
    assert [u for u, _ in requests].count(angelone._CANDLE_URL) == 2
    assert df.index.tz is None and str(df.index[0].date()) == "2015-01-01"
    assert df.attrs["currency"] == "INR"


def test_angelone_needs_all_four_credentials(angel):
    angel.totp_secret = ""
    with pytest.raises(EnvironmentError, match="TOTP"):
        angelone.fetch_angelone("RELIANCE", "2024-01-01", "2024-02-01")


def test_angelone_does_not_repeat_a_failed_login(monkeypatch, angel):
    logins = []

    def post(url, **kwargs):
        logins.append(url)
        return httpx.Response(200, json={"status": False, "message": "Invalid totp"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(angelone.httpx, "post", post)
    for _ in range(3):
        with pytest.raises(ValueError, match="Invalid totp"):
            angel._get_jwt()
    assert len(logins) == 1
