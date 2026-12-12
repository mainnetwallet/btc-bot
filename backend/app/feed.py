"""BTC price ticks: Chainlink via Polymarket RTDS, Binance as a paper-mode fallback."""
import asyncio
import json
import logging
import time

import requests
import websockets

log = logging.getLogger("bot")
# unix second -> price. `ticks` holds exactly one source at a time, never a mix.
ticks: dict[int, float] = {}
chainlink: dict[int, float] = {}
binance: dict[int, float] = {}


async def feed():
    sub = {"action": "subscribe", "subscriptions": [{
        "topic": "crypto_prices_chainlink", "type": "*",
        "filters": json.dumps({"symbol": "btc/usd"}, separators=(",", ":"))}]}
    while True:
        try:
            async with websockets.connect("wss://ws-live-data.polymarket.com") as ws:
                await ws.send(json.dumps(sub))

                async def ping():
                    while True:
                        await asyncio.sleep(5)
                        await ws.send("PING")

                task = asyncio.create_task(ping())
                seen = 0
                try:
                    while True:
                        raw = await asyncio.wait_for(ws.recv(), 15)
                        if seen < 3 and raw != "PONG":
                            seen += 1
                            log.info("rtds: %s", raw[:200])
                        if not raw.startswith("{"):
                            continue
                        msg = json.loads(raw)
                        p = msg.get("payload") or {}
                        if (msg.get("topic") == "crypto_prices_chainlink"
                                and p.get("symbol") == "btc/usd" and "value" in p):
                            chainlink[int(p["timestamp"]) // 1000] = float(p["value"])
                            for k in [k for k in chainlink if k < time.time() - 2000]:
                                del chainlink[k]
                finally:
                    task.cancel()
        except Exception as e:
            log.warning("feed reconnect: %r", e)
            await asyncio.sleep(2)


def fetch_binance(limit):
    r = requests.get("https://data-api.binance.vision/api/v3/klines", timeout=5,
                     params={"symbol": "BTCUSDT", "interval": "1s", "limit": limit})
    r.raise_for_status()
    return {int(k[0]) // 1000: float(k[4]) for k in r.json()}


def select(live, now):
    """Fill `ticks` from one source and return its name."""
    start = int(now // 900 * 900)
    # Chainlink must be fresh and cover the averaging minute before this window.
    ok = (bool(chainlink) and now - max(chainlink) <= 10
          and min(chainlink) <= start - 61)
    name, source = ("Chainlink", chainlink) if ok or live else ("Binance", binance)
    ticks.clear()
    ticks.update(source)
    return name


async def fallback():
    """Keep about 16 minutes of Binance 1s prices for paper mode."""
    while True:
        try:
            binance.update(await asyncio.to_thread(fetch_binance, 10 if binance else 1000))
            if max(binance) - min(binance) > 2000 or time.time() - max(binance) > 8:
                binance.clear()
            for k in [k for k in binance if k < time.time() - 1100]:
                del binance[k]
        except Exception as e:
            log.warning("binance: %r", e)
        await asyncio.sleep(1)
