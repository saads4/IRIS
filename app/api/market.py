"""
GET /quote/{symbol}   — latest quote from Angel One or yfinance.
GET /symbols/search   — symbol lookup.
"""
import re

from fastapi import APIRouter, HTTPException, Query

from app.data.loader import split_exchange
from app.data.providers import angelone, yfinance_provider
from app.nlp.schema import ASSET_PATTERN, DataProvider
from app.utils.logger import get_logger

log = get_logger(__name__)
router = APIRouter()

Exchange = Query(None, pattern="^(NSE|BSE)$", description="Default: NSE for Angel One, auto-detect for yfinance")


@router.get("/quote/{symbol}")
def get_quote(symbol: str, exchange: str | None = Exchange, provider: DataProvider = "angelone"):
    if not re.match(ASSET_PATTERN, symbol.upper()):
        raise HTTPException(status_code=400, detail="Invalid symbol")
    default = "NSE" if provider == "angelone" else "AUTO"
    ticker, exch = split_exchange(symbol.upper(), exchange or default)
    try:
        if provider == "yfinance":
            return yfinance_provider.fetch_quote_yfinance(ticker, exch)
        return angelone.fetch_quote(ticker, exch)
    except EnvironmentError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        log.error(f"[Quote] {symbol} via {provider}: {e}", exc_info=True)
        raise HTTPException(status_code=502, detail=f"{provider} did not return a quote")


@router.get("/symbols/search")
def search_symbols(q: str = Query(min_length=1, max_length=50), exchange: str = Query("NSE", pattern="^(NSE|BSE)$"),
                   provider: DataProvider = "angelone"):
    """`exchange` applies to Angel One only; yfinance searches all markets."""
    try:
        if provider == "yfinance":
            return yfinance_provider.search_yfinance(q)
        return angelone.get_client().search(q, exchange)
    except Exception as e:
        log.error(f"[SymbolSearch] {provider}: {e}", exc_info=True)
        raise HTTPException(status_code=502, detail="Symbol search is unavailable")
