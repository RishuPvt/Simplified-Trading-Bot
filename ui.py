"""
Lightweight interactive terminal UI for the trading bot.
Uses only the standard library + the bot's own modules.
Provides a menu-driven interface without curses complexity.
"""

from __future__ import annotations

import os
import sys
import time
from typing import Optional

from .client import BinanceFuturesClient, BinanceAPIError
from .orders import OrderManager
from .validators import validate_all


# ANSI colour helpers (degrade gracefully on Windows without colour support)
def _c(code: str, text: str) -> str:
    if sys.stdout.isatty():
        return f"\033[{code}m{text}\033[0m"
    return text


GREEN  = lambda t: _c("32", t)
RED    = lambda t: _c("31", t)
YELLOW = lambda t: _c("33", t)
CYAN   = lambda t: _c("36", t)
BOLD   = lambda t: _c("1",  t)
DIM    = lambda t: _c("2",  t)


def _clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _header() -> None:
    print(CYAN(BOLD("╔══════════════════════════════════════════╗")))
    print(CYAN(BOLD("║   Binance Futures Testnet  ·  USDT-M     ║")))
    print(CYAN(BOLD("╚══════════════════════════════════════════╝")))
    print()


def _input(prompt: str) -> str:
    try:
        return input(YELLOW(f"  {prompt}: ")).strip()
    except (KeyboardInterrupt, EOFError):
        print()
        return ""


def _pause() -> None:
    input(DIM("\n  Press Enter to continue…"))


# ---------------------------------------------------------------------------
# Individual screens
# ---------------------------------------------------------------------------

def screen_place_order(manager: OrderManager) -> None:
    _clear()
    _header()
    print(BOLD("  ── Place New Order ──\n"))

    symbol    = _input("Symbol       (e.g. BTCUSDT)")
    side      = _input("Side         (BUY / SELL)").upper()
    otype     = _input("Order Type   (MARKET / LIMIT)").upper()
    qty_str   = _input("Quantity     (e.g. 0.001)")
    price_str = None
    if otype == "LIMIT":
        price_str = _input("Limit Price  (e.g. 60000)")

    print()
    try:
        params = validate_all(
            symbol=symbol,
            side=side,
            order_type=otype,
            quantity=qty_str,
            price=price_str,
        )
    except ValueError as exc:
        print(RED(f"  ✗ Validation error: {exc}"))
        _pause()
        return

    # Confirm
    print(BOLD("  ── Confirm Order ────────────────────────"))
    print(f"  Symbol   : {params['symbol']}")
    print(f"  Side     : {params['side']}")
    print(f"  Type     : {params['order_type']}")
    print(f"  Quantity : {params['quantity']}")
    if params["price"]:
        print(f"  Price    : {params['price']}")
    print(BOLD("  ─────────────────────────────────────────"))
    confirm = _input("Submit order? (y/n)").lower()
    if confirm != "y":
        print(DIM("  Cancelled."))
        _pause()
        return

    print(DIM("\n  Submitting…"))
    result = manager.place_order(**params)

    print()
    if result.success:
        print(GREEN(result.pretty()))
    else:
        print(RED(result.pretty()))

    _pause()


def screen_account(client: BinanceFuturesClient) -> None:
    _clear()
    _header()
    print(BOLD("  ── Account Balance ──\n"))
    try:
        data = client.get_account()
        assets = data.get("assets", [])
        usdt = next((a for a in assets if a.get("asset") == "USDT"), None)
        if usdt:
            print(f"  Wallet Balance   : {GREEN(usdt.get('walletBalance', 'N/A'))}")
            print(f"  Unrealised PnL   : {usdt.get('unrealizedProfit', 'N/A')}")
            print(f"  Margin Balance   : {usdt.get('marginBalance', 'N/A')}")
            print(f"  Available Margin : {GREEN(usdt.get('availableBalance', 'N/A'))}")
        else:
            print(RED("  No USDT asset found."))
    except BinanceAPIError as exc:
        print(RED(f"  API Error: {exc}"))
    except Exception as exc:
        print(RED(f"  Error: {exc}"))
    _pause()


def screen_ping(client: BinanceFuturesClient) -> None:
    _clear()
    _header()
    print(BOLD("  ── Connectivity Check ──\n"))
    print(DIM("  Pinging testnet…"))
    ok = client.ping()
    if ok:
        print(GREEN("  ✓  Testnet is reachable."))
    else:
        print(RED("  ✗  Cannot reach testnet. Check your network."))
    _pause()


# ---------------------------------------------------------------------------
# Main menu loop
# ---------------------------------------------------------------------------

MENU = [
    ("1", "Place Order"),
    ("2", "Account Balance"),
    ("3", "Ping Testnet"),
    ("q", "Quit"),
]


def _draw_menu() -> None:
    _clear()
    _header()
    print(BOLD("  Main Menu\n"))
    for key, label in MENU:
        print(f"    {CYAN(BOLD(key))}  {label}")
    print()


def launch_ui(api_key: str, api_secret: str) -> None:
    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
        manager = OrderManager(client)
    except ValueError as exc:
        print(RED(f"Configuration error: {exc}"), file=sys.stderr)
        sys.exit(1)

    while True:
        _draw_menu()
        choice = _input("Select option").lower()

        if choice == "1":
            screen_place_order(manager)
        elif choice == "2":
            screen_account(client)
        elif choice == "3":
            screen_ping(client)
        elif choice in ("q", "quit", "exit"):
            print(DIM("\n  Goodbye.\n"))
            break
        else:
            print(RED("  Invalid option. Try again."))
            time.sleep(0.8)
