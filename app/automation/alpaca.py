"""Minimal client for Alpaca's PAPER trading API. It cannot reach a live account."""
from __future__ import annotations

import httpx

from app.config import settings

# Deliberately not configurable: live trading uses a different host.
PAPER_URL = "https://paper-api.alpaca.markets/v2"


class BrokerError(Exception):
    """The broker refused or could not process a request."""


def is_configured() -> bool:
    return bool(settings.alpaca_api_key and settings.alpaca_secret_key)


class AlpacaPaperClient:
    def __init__(self, transport: httpx.BaseTransport | None = None):
        self._http = httpx.Client(
            base_url=PAPER_URL, timeout=15.0, transport=transport,
            headers={"APCA-API-KEY-ID": settings.alpaca_api_key,
                     "APCA-API-SECRET-KEY": settings.alpaca_secret_key},
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._http.close()

    def _call(self, method: str, path: str, *, missing_ok: bool = False, **kwargs) -> dict | None:
        try:
            resp = self._http.request(method, path, **kwargs)
        except httpx.HTTPError as e:
            raise BrokerError(f"Alpaca is unreachable: {type(e).__name__}") from e
        if resp.status_code == 404 and missing_ok:
            return None
        if resp.status_code in (401, 403) and method == "GET":
            raise BrokerError("Alpaca rejected the API keys. Use the keys of a paper account.")
        if resp.is_error:
            try:
                detail = resp.json().get("message", resp.text)
            except ValueError:
                detail = resp.text[:200]
            raise BrokerError(f"Alpaca error {resp.status_code}: {detail}")
        return resp.json() if resp.content else {}

    def account(self) -> dict:
        return self._call("GET", "/account")

    def asset(self, symbol: str) -> dict | None:
        return self._call("GET", f"/assets/{symbol}", missing_ok=True)

    def submit_market_order(self, symbol: str, side: str, qty: float, client_order_id: str) -> dict:
        # "day" orders sent after the close are queued for the next open.
        return self._call("POST", "/orders", json={
            "symbol": symbol, "side": side, "qty": f"{qty:g}", "type": "market",
            "time_in_force": "day", "client_order_id": client_order_id,
        })

    def order_by_client_id(self, client_order_id: str) -> dict | None:
        return self._call("GET", "/orders:by_client_order_id",
                          params={"client_order_id": client_order_id}, missing_ok=True)

    def cancel_order(self, order_id: str) -> None:
        self._call("DELETE", f"/orders/{order_id}", missing_ok=True)
