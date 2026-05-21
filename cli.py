#!/usr/bin/env python3
"""
trading_bot CLI entry point.

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --qty 0.01 --price 3200
  python cli.py account
  python cli.py ui
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Allow running as `python cli.py` from project root
sys.path.insert(0, str(Path(__file__).parent))

from bot.logging_config import setup_logging
from bot.client import BinanceFuturesClient
from bot.orders import OrderManager
from bot.validators import validate_all


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_credentials() -> tuple[str, str]:
    """Read API creds from env vars (preferred) or prompt the user."""
    key = os.environ.get("BINANCE_API_KEY", "").strip()
    secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not key:
        key = input("Enter Binance Testnet API Key   : ").strip()
    if not secret:
        secret = input("Enter Binance Testnet API Secret: ").strip()

    if not key or not secret:
        print("[ERROR] API key and secret are required.", file=sys.stderr)
        sys.exit(1)

    return key, secret


def _print_banner() -> None:
    banner = r"""
╔══════════════════════════════════════════════════════╗
║          Binance Futures Testnet Trading Bot         ║
║                  USDT-M Perpetuals                   ║
╚══════════════════════════════════════════════════════╝
"""
    print(banner)


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_place(args: argparse.Namespace, manager: OrderManager, logger) -> int:
    """Handle the 'place' sub-command."""

    # Validate inputs (raises ValueError on bad data)
    try:
        params = validate_all(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.qty,
            price=args.price,
        )
    except ValueError as exc:
        logger.error("Validation error: %s", exc)
        print(f"\n[VALIDATION ERROR] {exc}\n", file=sys.stderr)
        return 1

    # Print request summary
    print("\n─── Order Request ───────────────────────────────────")
    print(f"  Symbol     : {params['symbol']}")
    print(f"  Side       : {params['side']}")
    print(f"  Type       : {params['order_type']}")
    print(f"  Quantity   : {params['quantity']}")
    if params["price"]:
        print(f"  Price      : {params['price']}")
    print("─────────────────────────────────────────────────────\n")

    result = manager.place_order(
        symbol=params["symbol"],
        side=params["side"],
        order_type=params["order_type"],
        quantity=params["quantity"],
        price=params["price"],
    )

    print("─── Order Result ────────────────────────────────────")
    print(result.pretty())
    print("─────────────────────────────────────────────────────\n")

    if args.json and result.raw:
        print("─── Raw JSON Response ───────────────────────────────")
        print(json.dumps(result.raw, indent=2))
        print("─────────────────────────────────────────────────────\n")

    return 0 if result.success else 1


def cmd_account(args: argparse.Namespace, client: BinanceFuturesClient, logger) -> int:
    """Handle the 'account' sub-command – print USDT balance."""
    try:
        data = client.get_account()
        assets = data.get("assets", [])
        usdt = next((a for a in assets if a.get("asset") == "USDT"), None)
        print("\n─── Account Balance (USDT) ──────────────────────────")
        if usdt:
            print(f"  Wallet Balance  : {usdt.get('walletBalance', 'N/A')}")
            print(f"  Unrealised PnL  : {usdt.get('unrealizedProfit', 'N/A')}")
            print(f"  Margin Balance  : {usdt.get('marginBalance', 'N/A')}")
            print(f"  Available       : {usdt.get('availableBalance', 'N/A')}")
        else:
            print("  No USDT asset found in account.")
        print("─────────────────────────────────────────────────────\n")
        return 0
    except Exception as exc:
        logger.error("Failed to fetch account: %s", exc)
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


def cmd_ping(client: BinanceFuturesClient) -> int:
    """Quick connectivity check."""
    ok = client.ping()
    print(f"\n  Testnet reachable: {'✓ YES' if ok else '✗ NO'}\n")
    return 0 if ok else 1


def cmd_ui(args: argparse.Namespace) -> int:
    """Launch the lightweight terminal UI."""
    from bot.ui import launch_ui
    key, secret = _get_credentials()
    launch_ui(key, secret)
    return 0


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet (USDT-M) trading bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Console log level (default: INFO)",
    )

    subs = parser.add_subparsers(dest="command", required=True)

    # ── place ──────────────────────────────────────────────────────────────
    p_place = subs.add_parser("place", help="Place a new futures order")
    p_place.add_argument("--symbol", required=True, help="e.g. BTCUSDT")
    p_place.add_argument(
        "--side", required=True, choices=["BUY", "SELL"], type=str.upper
    )
    p_place.add_argument(
        "--type", required=True,
        choices=["MARKET", "LIMIT"], type=str.upper,
        dest="type",
    )
    p_place.add_argument("--qty", required=True, type=float, help="Order quantity")
    p_place.add_argument(
        "--price", type=float, default=None,
        help="Limit price (required for LIMIT orders)",
    )
    p_place.add_argument(
        "--json", action="store_true", help="Also print raw JSON response"
    )

    # ── account ────────────────────────────────────────────────────────────
    subs.add_parser("account", help="Show account balance")

    # ── ping ───────────────────────────────────────────────────────────────
    subs.add_parser("ping", help="Check testnet connectivity")

    # ── ui ─────────────────────────────────────────────────────────────────
    subs.add_parser("ui", help="Launch interactive terminal UI")

    return parser


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    _print_banner()
    parser = build_parser()
    args = parser.parse_args()

    logger = setup_logging(args.log_level)

    # UI command doesn't need credentials up front
    if args.command == "ui":
        sys.exit(cmd_ui(args))

    key, secret = _get_credentials()
    client = BinanceFuturesClient(api_key=key, api_secret=secret)
    manager = OrderManager(client)

    if args.command == "place":
        sys.exit(cmd_place(args, manager, logger))
    elif args.command == "account":
        sys.exit(cmd_account(args, client, logger))
    elif args.command == "ping":
        sys.exit(cmd_ping(client))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
