# BTC 15m bot

Fair-value bot for Polymarket's BTC 15-minute Up/Down market, with a FastAPI backend and a web dashboard.

**Paper mode is the default.** Trading may be illegal where you live; check before using real money. Do not use a VPN to bypass geoblocks.

## Requirements

Python 3.10+ and Git.

## Windows (PowerShell)

### 1. Install Python and Git (once per PC)

Skip this if `py --version` and `git --version` both work.

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Git.Git
```

Close PowerShell and open it again afterwards.

### 2. First run

```powershell
cd $HOME
git clone https://github.com/mainnetwallet/btc-bot.git
cd btc-bot
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --env-file .env
```

If `py` is not found, use `python` in its place. The `if` line creates `.env` only when it is missing, so your own values are never overwritten.

Open http://127.0.0.1:8000 and press **Start trading**. `.env.example` starts in paper mode (`LIVE=0`), so no real money is used.

### Create and edit `.env`

Run these inside the project folder (`cd $HOME\btc-bot`).

Create `.env` from the example, if it does not exist yet:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Open it in Notepad:

```powershell
notepad .env
```

`PRIVATE_KEY` and `CHAINLINK_API_KEY` must be filled in to get prices. A paper-mode `.env` looks like this:

```ini
LIVE=0
STAKE_USD=2
MAX_DAILY_USD=10
MIN_EDGE=0.06
PRIVATE_KEY=
FUNDER_ADDRESS=
SIGNATURE_TYPE=3
CHAINLINK_API_KEY=
```

Save with `Ctrl+S`, then stop the server (`Ctrl+C`) and start it again. Values saved on the dashboard's Settings page override `.env`. Never share your `.env` or private key.

### 3. Start the server again later

```powershell
cd $HOME\btc-bot
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --env-file .env
```

Keep the PowerShell window open while the bot runs. Press `Ctrl+C` to stop the server. After a restart, press **Start trading** again.

### 4. Update to the newest code

Stop the server first, then:

```powershell
cd $HOME\btc-bot
git pull
if (!(Test-Path .venv)) { py -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --env-file .env
```

Reload the browser with `Ctrl+F5`.

### Troubleshooting

| Problem | Fix |
| --- | --- |
| `py`, `python` or `git` is not recognized | Do step 1, then open a new PowerShell window |
| `.\.venv\Scripts\python.exe` is not recognized | The virtual environment is missing. Run `py -m venv .venv` inside `btc-bot`, then the `pip install` line |
| Port 8000 is already in use | Add `--port 8001` to the end of the start command and open http://127.0.0.1:8001 |
| `No module named app` | Run `cd $HOME\btc-bot` first |
| `Trading is blocked in ...` | Polymarket does not allow trading from your location, so the server will not start. Do not use a VPN to get around it |
| `Waiting for ... price data` | Wait a few minutes and check your internet connection |
| The page does not open | Check that the server window is still running and read its last lines, or `bot.log` |

## macOS / Linux

```bash
git clone https://github.com/mainnetwallet/btc-bot.git
cd btc-bot
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --app-dir backend --env-file .env
```

Later, run only the last command from inside `btc-bot`.

## Dashboard

- **Overview**: time left, BTC price against the price to beat, Up and Down edge, and why the bot is or isn't trading.
- **Trades**: signal history and CSV download.
- **Settings**: stake, daily limit, minimum edge and late scaling.
- **Logs**: the last lines of `bot.log`.

Prices come only from the Chainlink feed, in paper mode too. Without it the bot shows a waiting message and does not trade.

## Settings (.env)

| Name | Meaning |
| --- | --- |
| `LIVE` | `0` paper, `1` real money |
| `STAKE_USD` | Amount per trade |
| `MAX_DAILY_USD` | Total buys allowed per UTC day |
| `MIN_EDGE` | Minimum model edge after fee |
| `LATE_SCALE` | `1` (default) shrinks the stake and raises the required edge as the window runs out, `0` keeps them fixed. `STAKE_USD` and `MIN_EDGE` apply at the start of the window |
| `PRIVATE_KEY` | Needed for the price feed in both modes. For paper mode use a new, empty wallet |
| `FUNDER_ADDRESS`, `SIGNATURE_TYPE` | Needed only when `LIVE=1` |
| `CHAINLINK_API_KEY` | Chainlink key; with `PRIVATE_KEY` it enables the Chainlink feed |

The dashboard's Settings page can change stake, daily limit, minimum edge and late scaling. Saved values are kept in `data/settings_paper.json` or `data/settings_live.json` and override `.env`; delete the file to go back.

Never commit `.env`. Use a separate wallet with a small balance.

## Tests

```bash
cd backend
python -m pytest
```

## Limits

- The Chainlink feed (PolyBolt) needs `PRIVATE_KEY` and `CHAINLINK_API_KEY`, in paper mode too.
- After a start the bot needs about 20 minutes of prices before it can trade.
- The PolyBolt feed and order placement have not been tested against Polymarket.
- Paper results ignore slippage and latency, and a paper trade left open through a long restart is marked unknown.
- The dashboard has no login. Keep it on 127.0.0.1.
- Winning positions may need to be claimed in the Polymarket UI.
