"""FastAPI app: API, dashboard and the background bot."""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import engine
from .config import LIVE, MAX_DAILY, ROOT
from .feed import fallback, feed
from .polymarket import get_json


@asynccontextmanager
async def lifespan(_app):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(ROOT / "bot.log")])
    geo = get_json("https://polymarket.com/api/geoblock")
    if geo.get("blocked"):
        raise RuntimeError(f"Trading is blocked in {geo.get('country')}")
    tasks = [asyncio.create_task(feed()), asyncio.create_task(engine.trade_loop())]
    if not LIVE:
        tasks.append(asyncio.create_task(fallback()))
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.get("/api/status")
def get_status():
    return {**engine.status, "live": LIVE, "max_daily": MAX_DAILY, "trades": list(engine.trades)}


@app.post("/api/{action}")
def control(action: str, x_bot: str | None = Header(default=None)):
    # The custom header stops other websites from controlling the bot.
    if x_bot != "1" or action not in ("start", "stop"):
        raise HTTPException(403)
    engine.status["running"] = action == "start"
    return {"running": engine.status["running"]}


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
