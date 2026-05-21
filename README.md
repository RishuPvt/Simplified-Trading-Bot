# Binance Futures Testnet Trading Bot

A structured, production-style Python CLI application for placing **MARKET** and **LIMIT** orders on the [Binance Futures USDT-M Testnet](https://testnet.binancefuture.com).

---

## Features

| Feature | Detail |
|---|---|
| Order types | `MARKET`, `LIMIT` |
| Sides | `BUY`, `SELL` |
| Validation | Symbol, side, type, quantity, price |
| Logging | Rotating file + console, structured format |
| Error handling | API errors, network failures, bad input |
| UI | Interactive terminal menu (`ui` command) |
| Architecture | Client / Orders / Validators / CLI in separate layers |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Low-level REST client (HMAC signing, HTTP)
│   ├── orders.py          # High-level order placement logic
│   ├── validators.py      # Input validation helpers
│   ├── logging_config.py  # Structured rotating-file logger
│   └── ui.py              # Interactive terminal UI
├── cli.py                 # CLI entry point (argparse)
├── logs/
│   └── trading_bot.log    # Auto-created on first run
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Get Testnet API Credentials

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in (or create an account – GitHub login works)
3. Navigate to **API Key** → **Generate**
4. Copy your **API Key** and **Secret Key**

### 2. Install Dependencies

```bash
cd trading_bot
pip install -r requirements.txt
```

> Only `requests` is required. Python 3.8+ is sufficient.

### 3. Set Environment Variables (recommended)

```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"
```

Or you can enter them interactively when prompted.

---

## Running Examples

### Place a MARKET BUY order

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
```

### Place a LIMIT SELL order

```bash
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --qty 0.01 --price 3200
```

### Show raw JSON response alongside the formatted output

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001 --json
```

### Check account balance

```bash
python cli.py account
```

### Check testnet connectivity

```bash
python cli.py ping
```

### Launch the interactive terminal UI

```bash
python cli.py ui
```

### Increase log verbosity (DEBUG)

```bash
python cli.py --log-level DEBUG place --symbol BTCUSDT --side BUY --type MARKET --qty 0.001
```

---

## Example Output

```
╔══════════════════════════════════════════════════════╗
║          Binance Futures Testnet Trading Bot         ║
║                  USDT-M Perpetuals                   ║
╚══════════════════════════════════════════════════════╝

─── Order Request ───────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
─────────────────────────────────────────────────────

─── Order Result ────────────────────────────────────
  ✓  Order placed successfully
     Order ID       : 4046832547
     Client OID     : web_xKzL9mQpTrH4yFd8
     Symbol         : BTCUSDT
     Side           : BUY
     Type           : MARKET
     Status         : FILLED
     Orig Qty       : 0.001
     Executed Qty   : 0.001
     Avg Price      : 65432.10
─────────────────────────────────────────────────────
```

---

## Log File

Logs are written to `logs/trading_bot.log` automatically.

```
2025-07-14T10:02:03 | INFO     | trading_bot.orders | ORDER REQUEST | symbol=BTCUSDT side=BUY type=MARKET qty=0.001 price=None
2025-07-14T10:02:03 | DEBUG    | trading_bot.client | POST https://testnet.binancefuture.com/fapi/v1/order  params={...}
2025-07-14T10:02:03 | DEBUG    | trading_bot.client | HTTP 200  body={...}
2025-07-14T10:02:03 | INFO     | trading_bot.orders | ORDER RESPONSE | orderId=4046832547 status=FILLED executedQty=0.001 avgPrice=65432.10
```

The file rotates at 5 MB, keeping 3 backups.

---

## Validation Rules

| Field | Rule |
|---|---|
| `symbol` | Non-empty, must end with `USDT` |
| `side` | Must be `BUY` or `SELL` (case-insensitive) |
| `type` | Must be `MARKET` or `LIMIT` (case-insensitive) |
| `quantity` | Positive float |
| `price` | Required for `LIMIT`; must be a positive float; ignored for `MARKET` |

---

## Assumptions

1. **USDT-M Perpetuals only** – the bot targets `/fapi/v1/order` (linear futures). For coin-margined futures (`dapi`) a separate base URL and endpoint would be needed.
2. **Testnet only** – the `BASE_URL` is hard-coded to `https://testnet.binancefuture.com`. Switching to mainnet requires changing that constant in `bot/client.py`.
3. **`timeInForce = GTC`** for all LIMIT orders (Good Till Cancelled). Extend `OrderManager.place_order` if IOC/FOK is needed.
4. **No position management** – this bot places orders only; it does not track open positions or PnL beyond what the `/fapi/v2/account` endpoint returns.
5. **Single threaded** – the CLI is synchronous. For high-frequency use, replace `requests` with `httpx` + `asyncio`.
6. **Symbol validation** is lightweight (suffix check). The exchange enforces the authoritative rules and returns a clear error if a symbol is unknown.
