"""BTC price ticks: Chainlink via Polymarket PolyBolt."""
import asyncio
import json
import logging
import os
import time

import websockets
from py_clob_client_v2 import ClobClient

log = logging.getLogger("bot")
URL = "wss://ws-live-v2.polymarket.com/ws"
# unix second -> price. `ticks` is the trading loop's copy of `chainlink`.
ticks: dict[int, float] = {}
chainlink: dict[int, float] = {}


def on_message(msg):
    """Store Chainlink points from a PolyBolt snapshot or live frame."""
    if msg.get("op") == "error":
        raise RuntimeError(f"PolyBolt refused: {msg.get('code')}")
    p = msg.get("payload") or {}
    # The server may fall back to another vendor, so check the source.
    if msg.get("channel") != "price.crypto" or p.get("source") != "chainlink":
        return
    for point in p.get("data", [p]):
        value = point.get("full_accuracy_value") or point["value"]
        chainlink[int(point["timestamp"]) // 1000] = float(value)
    for k in [k for k in chainlink if k < time.time() - 2000]:
        del chainlink[k]


def auth_frame():
    creds = ClobClient(host="https://clob.polymarket.com", chain_id=137,
                       key=os.environ["PRIVATE_KEY"]).create_or_derive_api_key()
    return {"op": "auth", "rid": "a1", "chainlink_api_key": os.environ["CHAINLINK_API_KEY"],
            "auth": {"apiKey": creds.api_key, "secret": creds.api_secret,
                     "passphrase": creds.api_passphrase}}


async def feed():
    if not (os.getenv("PRIVATE_KEY") and os.getenv("CHAINLINK_API_KEY")):
        log.info("Chainlink feed off: set PRIVATE_KEY and CHAINLINK_API_KEY in .env to enable it")
        return
    sub = {"op": "subscribe", "rid": "s1", "subscriptions": [
        {"channel": "price.crypto", "filter": {"symbol": "btcusd", "provider": "chainlink"}}]}
    delay = 2
    while True:
        try:
            auth = await asyncio.to_thread(auth_frame)
            async with websockets.connect(URL) as ws:
                await ws.send(json.dumps(auth))
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), 30))
                    if msg.get("op") == "authed":
                        await ws.send(json.dumps(sub))
                    on_message(msg)
                    delay = 2
        except Exception as e:
            log.warning("chainlink feed: %r (retry in %ss)", e, delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)


def sync():
    """Copy the latest Chainlink prices into `ticks`."""
    ticks.clear()
    ticks.update(chainlink)
