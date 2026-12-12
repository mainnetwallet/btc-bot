# BTC 15m bot

Fair-value bot for Polymarket's BTC 15-minute Up/Down market, with a FastAPI backend and a web dashboard.

**Paper mode is the default.** Trading may be illegal where you live; check before using real money. Do not use a VPN to bypass geoblocks.

## Requirements

Python 3.10+ and Git.

## Clone and run

```bash
git clone https://github.com/mainnetwallet/btc-bot.git
cd btc-bot
```

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --app-dir backend --env-file .env
```

If activation is blocked, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --app-dir backend --env-file .env
```

Open http://127.0.0.1:8000 and press **Start trading**. If the Chainlink feed is silent, paper mode uses Binance prices as an estimate. Live mode never does.

## Settings (.env)

| Name | Meaning |
| --- | --- |
| `LIVE` | `0` paper, `1` real money |
| `STAKE_USD` | Amount per trade |
| `MAX_DAILY_USD` | Total buys allowed per UTC day |
| `MIN_EDGE` | Minimum model edge after fee |
| `LATE_SCALE` | `1` (default) shrinks the stake and raises the required edge as the window runs out, `0` keeps them fixed. `STAKE_USD` and `MIN_EDGE` apply at the start of the window |
| `PRIVATE_KEY`, `FUNDER_ADDRESS`, `SIGNATURE_TYPE` | Needed only when `LIVE=1` |
| `CHAINLINK_API_KEY` | Chainlink key; with `PRIVATE_KEY` it enables the Chainlink feed |

The dashboard's Settings page can change stake, daily limit, minimum edge and late scaling. Saved values are kept in `data/settings_paper.json` or `data/settings_live.json` and override `.env`; delete the file to go back.

Never commit `.env`. Use a separate wallet with a small balance.

## Tests

```bash
cd backend
python -m pytest
```

## Limits

- The Chainlink feed (PolyBolt) needs `PRIVATE_KEY` and `CHAINLINK_API_KEY`. Without them paper mode uses Binance and live mode does not trade.
- Binance estimates can disagree with official settlement in close windows.
- The PolyBolt feed and order placement have not been tested against Polymarket.
- Paper results ignore slippage and latency, and a paper trade left open through a long restart is marked unknown.
- The dashboard has no login. Keep it on 127.0.0.1.
- Winning positions may need to be claimed in the Polymarket UI.
