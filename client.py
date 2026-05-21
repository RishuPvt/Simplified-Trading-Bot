"""
Low-level Binance Futures Testnet REST client.

Handles HMAC-SHA256 request signing, timestamping, and HTTP execution.
All requests and responses are logged at DEBUG level.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot.client")

BASE_URL = "https://testnet.binancefuture.com"
_RECV_WINDOW = 5000  # ms


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error payload."""

    def __init__(self, code: int, msg: str) -> None:
        self.code = code
        self.msg = msg
        super().__init__(f"Binance API error {code}: {msg}")


class BinanceFuturesClient:
    """
    Thin, reusable wrapper around the Binance Futures USDT-M REST API
    (testnet edition).

    Usage::

        client = BinanceFuturesClient(api_key="...", api_secret="...")
        resp = client.new_order(symbol="BTCUSDT", side="BUY",
                                order_type="MARKET", quantity=0.001)
    """

    def __init__(self, api_key: str, api_secret: str, timeout: int = 10) -> None:
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.debug("BinanceFuturesClient initialised (base=%s)", BASE_URL)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> dict:
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = _RECV_WINDOW
        query = urlencode(params)
        sig = hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()
        params["signature"] = sig
        return params

    def _post(self, path: str, params: dict) -> dict:
        url = BASE_URL + path
        signed = self._sign(params)
        logger.debug("POST %s  params=%s", url, {k: v for k, v in signed.items() if k != "signature"})
        try:
            resp = self._session.post(url, data=signed, timeout=self._timeout)
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error on POST %s: %s", url, exc)
            raise
        except requests.exceptions.Timeout:
            logger.error("Request timed out (POST %s)", url)
            raise

        logger.debug("HTTP %s  body=%s", resp.status_code, resp.text[:500])
        return self._parse(resp)

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        url = BASE_URL + path
        p = self._sign(params or {})
        logger.debug("GET %s  params=%s", url, {k: v for k, v in p.items() if k != "signature"})
        try:
            resp = self._session.get(url, params=p, timeout=self._timeout)
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error on GET %s: %s", url, exc)
            raise
        except requests.exceptions.Timeout:
            logger.error("Request timed out (GET %s)", url)
            raise

        logger.debug("HTTP %s  body=%s", resp.status_code, resp.text[:500])
        return self._parse(resp)

    @staticmethod
    def _parse(resp: requests.Response) -> Any:
        try:
            data = resp.json()
        except ValueError:
            resp.raise_for_status()
            return {}

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            # Binance error payload: {"code": -1121, "msg": "Invalid symbol."}
            raise BinanceAPIError(data["code"], data.get("msg", "Unknown error"))

        resp.raise_for_status()
        return data

    # ------------------------------------------------------------------
    # Public API surface
    # ------------------------------------------------------------------

    def new_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None = None,
        time_in_force: str = "GTC",
    ) -> dict:
        """
        POST /fapi/v1/order

        Places a new MARKET or LIMIT order.
        Returns the raw Binance response dict.
        """
        params: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }
        if order_type == "LIMIT":
            if price is None:
                raise ValueError("price is required for LIMIT orders")
            params["price"] = price
            params["timeInForce"] = time_in_force

        logger.info(
            "Placing %s %s order | symbol=%s qty=%s price=%s",
            side, order_type, symbol, quantity, price,
        )
        return self._post("/fapi/v1/order", params)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """GET /fapi/v1/order – fetch order status."""
        return self._get("/fapi/v1/order", {"symbol": symbol, "orderId": order_id})

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """DELETE /fapi/v1/order – cancel an open order."""
        url = BASE_URL + "/fapi/v1/order"
        params = self._sign({"symbol": symbol, "orderId": order_id})
        resp = self._session.delete(url, params=params, timeout=self._timeout)
        return self._parse(resp)

    def get_account(self) -> dict:
        """GET /fapi/v2/account – account balances & positions."""
        return self._get("/fapi/v2/account")

    def ping(self) -> bool:
        """Return True if the testnet is reachable."""
        try:
            r = self._session.get(BASE_URL + "/fapi/v1/ping", timeout=self._timeout)
            return r.status_code == 200
        except Exception:
            return False
