"""FastAPI app: API, dashboard and the background bot."""
import asyncio
import logging
from collections import deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import engine
from .config import LIVE, ROOT, save_settings, settings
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
async def get_status():
    return {**engine.status, "live": LIVE, "settings": settings, "trades": list(engine.trades)}


class Settings(BaseModel):
    stake: float
    max_daily: float
    min_edge: float
    late_scale: bool


@app.post("/api/settings")
async def set_settings(new: Settings, x_bot: str | None = Header(default=None)):
    if x_bot != "1":
        raise HTTPException(403)
    try:
        save_settings(new.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e))
    return settings


@app.get("/api/logs")
def get_logs():
    path = ROOT / "bot.log"
    if not path.exists():
        return {"lines": []}
    with path.open(errors="replace") as f:
        return {"lines": list(deque(f, maxlen=200))}


@app.get("/api/trades.csv")
async def trades_csv():
    cols = ["time", "side", "ask", "edge", "stake", "result", "pnl"]
    rows = [",".join(str(t.get(c, "")) for c in cols) for t in engine.trades]
    return Response("\n".join([",".join(cols), *rows]), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=trades.csv"})


@app.post("/api/{action}")
def control(action: str, x_bot: str | None = Header(default=None)):
    # The custom header stops other websites from controlling the bot.
    if x_bot != "1" or action not in ("start", "stop"):
        raise HTTPException(403)
    engine.status["running"] = action == "start"
    return {"running": engine.status["running"]}


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
