"""
High-level order placement logic.

Sits between the CLI layer and the raw BinanceFuturesClient.
Formats responses and drives logging.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .client import BinanceFuturesClient, BinanceAPIError

logger = logging.getLogger("trading_bot.orders")


@dataclass
class OrderResult:
    success: bool
    order_id: int | None = None
    client_order_id: str | None = None
    symbol: str = ""
    side: str = ""
    order_type: str = ""
    status: str = ""
    orig_qty: str = ""
    executed_qty: str = ""
    avg_price: str = ""
    price: str = ""
    raw: dict = field(default_factory=dict)
    error: str = ""

    # ------------------------------------------------------------------
    def pretty(self) -> str:
        """Return a human-readable summary string."""
        if not self.success:
            return f"  ✗  Order FAILED: {self.error}"

        lines = [
            f"  ✓  Order placed successfully",
            f"     Order ID       : {self.order_id}",
            f"     Client OID     : {self.client_order_id}",
            f"     Symbol         : {self.symbol}",
            f"     Side           : {self.side}",
            f"     Type           : {self.order_type}",
            f"     Status         : {self.status}",
            f"     Orig Qty       : {self.orig_qty}",
            f"     Executed Qty   : {self.executed_qty}",
        ]
        if self.avg_price and self.avg_price != "0":
            lines.append(f"     Avg Price      : {self.avg_price}")
        if self.price and self.price != "0":
            lines.append(f"     Limit Price    : {self.price}")
        return "\n".join(lines)


def _parse_response(raw: dict) -> OrderResult:
    return OrderResult(
        success=True,
        order_id=raw.get("orderId"),
        client_order_id=raw.get("clientOrderId"),
        symbol=raw.get("symbol", ""),
        side=raw.get("side", ""),
        order_type=raw.get("type", ""),
        status=raw.get("status", ""),
        orig_qty=raw.get("origQty", ""),
        executed_qty=raw.get("executedQty", ""),
        avg_price=raw.get("avgPrice", raw.get("price", "0")),
        price=raw.get("price", ""),
        raw=raw,
    )


class OrderManager:
    """
    Orchestrates order placement, logging, and result formatting.

    Separates business logic from the raw HTTP client so tests can
    inject a mock client without touching network code.
    """

    def __init__(self, client: BinanceFuturesClient) -> None:
        self._client = client

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None = None,
    ) -> OrderResult:
        """
        Place a MARKET or LIMIT futures order and return a structured result.
        Never raises; failures are captured in OrderResult.error.
        """
        logger.info(
            "ORDER REQUEST | symbol=%s side=%s type=%s qty=%s price=%s",
            symbol, side, order_type, quantity, price,
        )

        try:
            raw = self._client.new_order(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
            )
        except BinanceAPIError as exc:
            logger.error("Binance API error: code=%s msg=%s", exc.code, exc.msg)
            return OrderResult(success=False, error=str(exc))
        except Exception as exc:
            logger.exception("Unexpected error placing order: %s", exc)
            return OrderResult(success=False, error=f"Unexpected error: {exc}")

        result = _parse_response(raw)
        logger.info(
            "ORDER RESPONSE | orderId=%s status=%s executedQty=%s avgPrice=%s",
            result.order_id, result.status, result.executed_qty, result.avg_price,
        )
        return result
