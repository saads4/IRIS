"""
GET /api/quote/{symbol}     — Real-time quote via Angel One SmartAPI or yfinance.
GET /api/symbols/search     — Search symbols (Angel One SmartAPI or yfinance lookup).
"""
from __future__ import annotations
from fastapi import APIRouter, HTTPException, Query
from app.utils.logger import get_logger

log = get_logger(__name__)
router = APIRouter()


@router.get("/quote/{symbol}")
async def get_quote(
    symbol: str,
    exchange: str = Query("NSE", pattern="^(NSE|BSE|US|NYSE|NASDAQ)$"),
    provider: str = Query("angelone", pattern="^(angelone|yfinance)$"),
):
    """
    Fetch real-time quote for a symbol.

    Parameters
    ----------
    symbol   : Trading symbol e.g. RELIANCE, INFY, AAPL, SPY
    exchange : NSE (default), BSE, US, NYSE, NASDAQ
    provider : 'angelone' (default) or 'yfinance'
    """
    try:
        if provider == "yfinance":
            from app.data.providers.yfinance_provider import fetch_quote_yfinance
            data = fetch_quote_yfinance(symbol.upper(), exchange.upper())
        else:
            from app.data.providers.angelone import fetch_quote
            data = fetch_quote(symbol.upper(), exchange.upper())
        return data
    except EnvironmentError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        log.error(f"[Quote] Failed for {symbol}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Quote fetch failed: {e}")


@router.get("/symbols/search")
async def search_symbols(
    q: str = Query(..., min_length=1),
    exchange: str = Query("NSE"),
    provider: str = Query("angelone", pattern="^(angelone|yfinance)$"),
):
    """
    Search for symbols matching query string.

    - Angel One mode: searches SmartAPI instrument master (NSE/BSE).
    - yfinance mode: returns a single best-match using yfinance ticker info lookup.
    """
    try:
        if provider == "yfinance":
            # yfinance doesn't have a search API — do a direct Ticker lookup
            import yfinance as yf
            yf_sym = f"{q.upper()}.NS" if exchange.upper() == "NSE" else \
                     f"{q.upper()}.BO" if exchange.upper() == "BSE" else q.upper()
            ticker_obj = yf.Ticker(yf_sym)
            info = ticker_obj.info
            name = info.get("longName") or info.get("shortName") or yf_sym
            return [{"symbol": q.upper(), "exchange": exchange.upper(), "token": "N/A", "name": name, "yf_symbol": yf_sym}]

        # Angel One path
        from app.data.providers.angelone import get_client
        client = get_client()
        if not client._symbol_map:
            client._load_symbol_master()

        q_upper = q.upper()
        results = []
        for (exch, sym), token in client._symbol_map.items():
            if exch == exchange.upper() and q_upper in sym:
                results.append({"symbol": sym, "exchange": exch, "token": token})
                if len(results) >= 20:
                    break
        return results
    except Exception as e:
        log.error(f"[SymbolSearch] Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

