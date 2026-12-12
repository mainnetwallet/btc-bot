"""Trading loop plus the status the dashboard reads."""
import asyncio
import json
import logging
import os
import time
from collections import deque

from py_clob_client_v2 import MarketOrderArgs, OrderType, Side

from .config import FEE_RATE, LIVE, MIN_STAKE, MODE, ROOT, STATE, settings
from .feed import sync, ticks
from .polymarket import best_ask, make_client, market
from .pricing import fair_up, late_scale, strike, vol_from_ticks

log = logging.getLogger("bot")
status: dict = {"running": False}
TRADES = ROOT / "data" / f"trades_{MODE}.json"


def load_trades():
    try:
        return json.loads(TRADES.read_text())
    except (OSError, ValueError):
        return []


trades: deque = deque(load_trades(), maxlen=500)  # signals, newest first


def save_trades():
    TRADES.parent.mkdir(exist_ok=True)
    tmp = TRADES.with_suffix(".tmp")
    tmp.write_text(json.dumps(list(trades)))
    tmp.replace(TRADES)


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
        if final is None and time.time() > start + 2000:
            t["result"] = "unknown"  # price history is gone, e.g. after a restart
            save_trades()
            del open_paper[start]
            continue
        if final is None or time.time() < start + 901:
            continue
        # Compare prices from the same source; fall back to the recorded one.
        won = (final >= (strike(start) or t["k"])) == (t["side"] == "Up")
        pnl = t["shares"] * (1.0 if won else 0.0) - t["stake"] - t["fee"]
        t["result"] = f"{'win' if won else 'loss'} {pnl:+.2f}"
        t["pnl"] = round(pnl, 2)
        save_trades()
        log.info("PAPER %s %s", t["side"], t["result"])
        del open_paper[start]


async def trade_loop():
    client = await asyncio.to_thread(make_client) if LIVE else None
    tokens, vol, vol_at = {}, None, 0
    open_paper = {} if LIVE else {t["start"]: t for t in trades if t["result"] == "open"}
    while True:
        await asyncio.sleep(1)
        try:
            now = time.time()
            sync()
            settle(open_paper)
            start = int(now // 900 * 900)
            left = start + 900 - now
            state = load_state()
            last = max(ticks) if ticks else None
            k = strike(start)
            status.update(left=int(left), spent=state["spent"], strike=k,
                          spot=ticks.get(last), stale=last is None or now - last > 3,
                          p_up=None, ask_up=None, ask_down=None, edge_up=None, edge_down=None,
                          history=[[s - start, p] for s, p in sorted(ticks.items())
                                   if s >= start and s % 5 == 0],
                          note="")
            if status["stale"] or k is None:
                status["note"] = ("Waiting for Chainlink price data."
                                  if os.getenv("PRIVATE_KEY") and os.getenv("CHAINLINK_API_KEY")
                                  else "Set PRIVATE_KEY and CHAINLINK_API_KEY in .env, then restart.")
                status["checks"] = [["Price data ready", False]]
                continue
            if vol is None or now - vol_at > 60:
                vol, vol_at = vol_from_ticks(ticks, now), now
            if vol is None:
                status["note"] = "Collecting Chainlink prices for volatility (about 20 minutes)."
                status["checks"] = [["Volatility data ready", False]]
                continue
            if start not in tokens:
                tokens = {start: await asyncio.to_thread(market, start)}
            p_up = fair_up(last, k, start + 900, vol)
            # Late in the window one bp moves fair value more: size smaller, demand more edge.
            scale = late_scale(left / 60) if settings["late_scale"] else 1.0
            base = settings["stake"]
            stake = min(base, max(MIN_STAKE, round(base * scale, 2)))
            min_edge = settings["min_edge"] / scale
            quotes = {s: await asyncio.to_thread(best_ask, tokens[start][s]) for s in ("Up", "Down")}
            status.update(p_up=p_up, vol=vol, vol_source="Chainlink", stake=stake, min_edge=min_edge,
                          ask_up=quotes["Up"][0], ask_down=quotes["Down"][0])
            edges = {s: None if quotes[s][0] is None else
                     p - quotes[s][0] - FEE_RATE * quotes[s][0] * (1 - quotes[s][0])
                     for s, p in (("Up", p_up), ("Down", 1 - p_up))}
            checks = [
                ["Bot started", status["running"]],
                ["Inside entry window (10:00 to 0:30 left)", 30 <= left <= 600],
                ["No trade yet in this window", start not in state["traded"]],
                ["Daily budget available", state["spent"] + stake <= settings["max_daily"]],
                [f"Edge at least {min_edge:.1%}", any(
                    v is not None and v >= min_edge and 0.10 <= quotes[s][0] <= 0.90
                    and quotes[s][1] >= stake / quotes[s][0] for s, v in edges.items())],
            ]
            status.update(checks=checks, edge_up=edges["Up"], edge_down=edges["Down"])
            if (not status["running"] or start in state["traded"]
                    or state["spent"] + stake > settings["max_daily"] or not 30 <= left <= 600):
                continue
            for side, p in (("Up", p_up), ("Down", 1 - p_up)):
                ask, size = quotes[side]
                if ask is None or not 0.10 <= ask <= 0.90:
                    continue
                shares, fee_each = stake / ask, FEE_RATE * ask * (1 - ask)
                edge = p - ask - fee_each
                if edge < min_edge or size < shares or time.time() - max(ticks) > 3:
                    continue
                # Record first: an unclear order result must never be retried.
                state["traded"].append(start)
                state["spent"] += stake
                STATE.parent.mkdir(exist_ok=True)
                STATE.write_text(json.dumps(state))
                trade = {"time": int(now), "side": side, "ask": ask, "edge": edge, "stake": stake,
                         "k": k, "start": start, "shares": shares, "fee": shares * fee_each, "result": "open"}
                trades.appendleft(trade)
                save_trades()
                log.info("SIGNAL %s p=%.3f ask=%.2f edge=%.3f stake=%.2f", side, p, ask, edge, stake)
                if LIVE:
                    trade["result"] = "check Polymarket"
                    save_trades()
                    resp = await asyncio.to_thread(
                        client.create_and_post_market_order,
                        MarketOrderArgs(token_id=tokens[start][side], amount=stake,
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
