"""Settings from environment variables (.env)."""
import os
from pathlib import Path

LIVE = os.getenv("LIVE") == "1"
STAKE = float(os.getenv("STAKE_USD", "2"))
MAX_DAILY = float(os.getenv("MAX_DAILY_USD", "10"))
MIN_EDGE = float(os.getenv("MIN_EDGE", "0.06"))
FEE_RATE = 0.05  # BTC 5m/15m taker fee; re-check in the docs
TWAP_N = 60
ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / ("state_live.json" if LIVE else "state_paper.json")
