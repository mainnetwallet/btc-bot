"""Trading loop plus the status the dashboard reads."""
import asyncio
import json
import logging
import time
from collections import deque

from py_clob_client_v2 import MarketOrderArgs, OrderType, Side

from .config import FEE_RATE, LIVE, MAX_DAILY, MIN_EDGE, STAKE, STATE
from .feed import select, ticks
from .polymarket import annual_vol, best_ask, make_client, market
from .pricing import fair_up, strike

log = logging.getLogger("bot")
status: dict = {"running": False}
trades: deque = deque(maxlen=50)  # recent signals, newest first


def load_state():
    day = time.strftime("%Y-%m-%d", time.gmtime())
    s = json.loads(STATE.read_text()) if STATE.exists() else {}
    if s.get("day") != day:
        s = {"day": day, "spent": 0.0, "traded": s.get("traded", [])[-5:]}
    return s


def settle(open_paper):
    """Paper mode: score finished windows from our own ticks."""
    for start, t in list(open_paper.items()):
        final = strike(start + 900)
        if final is None or time.time() < start + 901:
            continue
        # Compare prices from the same source; fall back to the recorded one.
        won = (final >= (strike(start) or t["k"])) == (t["side"] == "Up")
        pnl = t["shares"] * (1.0 if won else 0.0) - STAKE - t["fee"]
        t["result"] = f"{'win' if won else 'loss'} {pnl:+.2f}"
        log.info("PAPER %s %s", t["side"], t["result"])
        del open_paper[start]


async def trade_loop():
    client = await asyncio.to_thread(make_client) if LIVE else None
    tokens, open_paper, vol, vol_at = {}, {}, None, 0
    while True:
        await asyncio.sleep(1)
        try:
            now = time.time()
            source = select(LIVE, now)
            settle(open_paper)
            start = int(now // 900 * 900)
            left = start + 900 - now
            state = load_state()
            last = max(ticks) if ticks else None
            k = strike(start)
            status.update(left=int(left), spent=state["spent"], strike=k,
                          spot=ticks.get(last), stale=last is None or now - last > 3,
                          p_up=None, ask_up=None, ask_down=None,
                          note="" if source == "Chainlink" else
                          "Using Binance prices as an estimate (paper only).")
            if status["stale"] or k is None:
                status["note"] = f"Waiting for {source} price data."
                continue
            if now - vol_at > 60:
                vol, vol_at = await asyncio.to_thread(annual_vol), now
            if start not in tokens:
                tokens = {start: await asyncio.to_thread(market, start)}
            p_up = fair_up(last, k, start + 900, vol)
            quotes = {s: await asyncio.to_thread(best_ask, tokens[start][s]) for s in ("Up", "Down")}
            status.update(p_up=p_up, vol=vol, ask_up=quotes["Up"][0], ask_down=quotes["Down"][0])
            if (not status["running"] or start in state["traded"]
                    or state["spent"] + STAKE > MAX_DAILY or not 30 <= left <= 600):
                continue
            for side, p in (("Up", p_up), ("Down", 1 - p_up)):
                ask, size = quotes[side]
                if ask is None or not 0.10 <= ask <= 0.90:
                    continue
                shares, fee_each = STAKE / ask, FEE_RATE * ask * (1 - ask)
                edge = p - ask - fee_each
                if edge < MIN_EDGE or size < shares or time.time() - max(ticks) > 3:
                    continue
                # Record first: an unclear order result must never be retried.
                state["traded"].append(start)
                state["spent"] += STAKE
                STATE.parent.mkdir(exist_ok=True)
                STATE.write_text(json.dumps(state))
                trade = {"time": int(now), "side": side, "ask": ask, "edge": edge,
                         "k": k, "shares": shares, "fee": shares * fee_each, "result": "open"}
                trades.appendleft(trade)
                log.info("SIGNAL %s p=%.3f ask=%.2f edge=%.3f", side, p, ask, edge)
                if LIVE:
                    trade["result"] = "check Polymarket"
                    resp = await asyncio.to_thread(
                        client.create_and_post_market_order,
                        MarketOrderArgs(token_id=tokens[start][side], amount=STAKE,
                                        side=Side.BUY, price=ask),
                        order_type=OrderType.FOK)
                    log.info("ORDER %s", resp)
                else:
                    open_paper[start] = trade
                break
        except Exception as e:
            status["note"] = f"Error: {e}"
            log.error("loop: %r", e)
            await asyncio.sleep(5)
