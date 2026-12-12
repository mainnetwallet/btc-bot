"""REST calls: Gamma, CLOB, Binance."""
import json
import math
import os
import statistics

import requests
from py_clob_client_v2 import ClobClient

from .config import TWAP_N


def get_json(url, **params):
    r = requests.get(url, params=params, timeout=5)
    r.raise_for_status()
    return r.json()


def annual_vol(window=60):
    """Realized vol from Binance 1m closes (proxy for the Chainlink feed)."""
    k = get_json("https://data-api.binance.vision/api/v3/klines",
                 symbol="BTCUSDT", interval="1m", limit=window + 2)
    closes = [float(x[4]) for x in k[:-1]]  # drop the unfinished candle
    rets = [math.log(b / a) for a, b in zip(closes, closes[1:])]
    return statistics.stdev(rets) * math.sqrt(525_600)


def market(start):
    ev = get_json("https://gamma-api.polymarket.com/events", slug=f"btc-updown-15m-{start}")
    m = ev[0]["markets"][0]
    cfg = m.get("cryptoMarketConfig") or ev[0].get("cryptoMarketConfig") or {}
    if isinstance(cfg, str):
        cfg = json.loads(cfg)
    if cfg.get("twapLookbackSeconds") != TWAP_N:
        raise RuntimeError(f"resolution rule is not the expected 60s TWAP: {cfg}")
    return dict(zip(json.loads(m["outcomes"]), json.loads(m["clobTokenIds"])))


def best_ask(token):
    asks = get_json("https://clob.polymarket.com/book", token_id=token).get("asks", [])
    if not asks:
        return None, 0.0
    price = min(float(a["price"]) for a in asks)
    return price, sum(float(a["size"]) for a in asks if float(a["price"]) == price)


def make_client():
    args = dict(host="https://clob.polymarket.com", chain_id=137, key=os.environ["PRIVATE_KEY"],
                signature_type=int(os.getenv("SIGNATURE_TYPE", "3")),
                funder=os.environ["FUNDER_ADDRESS"])
    creds = ClobClient(**args).create_or_derive_api_key()
    return ClobClient(**args, creds=creds)
