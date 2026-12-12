"""Chainlink BTC/USD ticks from Polymarket RTDS."""
import asyncio
import json
import logging
import time

import websockets

log = logging.getLogger("bot")
ticks: dict[int, float] = {}  # unix second -> price


async def feed():
    sub = {"action": "subscribe", "subscriptions": [{
        "topic": "crypto_prices_chainlink", "type": "*",
        "filters": json.dumps({"symbol": "btc/usd"})}]}
    while True:
        try:
            async with websockets.connect("wss://ws-live-data.polymarket.com") as ws:
                await ws.send(json.dumps(sub))

                async def ping():
                    while True:
                        await asyncio.sleep(5)
                        await ws.send("PING")

                task = asyncio.create_task(ping())
                try:
                    while True:
                        raw = await asyncio.wait_for(ws.recv(), 15)
                        if not raw.startswith("{"):
                            continue
                        msg = json.loads(raw)
                        p = msg.get("payload") or {}
                        if (msg.get("topic") == "crypto_prices_chainlink"
                                and p.get("symbol") == "btc/usd" and "value" in p):
                            ticks[int(p["timestamp"]) // 1000] = float(p["value"])
                            for k in [k for k in ticks if k < time.time() - 2000]:
                                del ticks[k]
                finally:
                    task.cancel()
        except Exception as e:
            log.warning("feed reconnect: %r", e)
            await asyncio.sleep(2)
