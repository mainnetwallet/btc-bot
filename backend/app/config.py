"""Settings from environment variables (.env)."""
import json
import os
from pathlib import Path

LIVE = os.getenv("LIVE") == "1"
STAKE = float(os.getenv("STAKE_USD", "2"))
MAX_DAILY = float(os.getenv("MAX_DAILY_USD", "10"))
MIN_EDGE = float(os.getenv("MIN_EDGE", "0.06"))
FEE_RATE = 0.05  # BTC 5m/15m taker fee; re-check in the docs
TWAP_N = 60
MIN_PER_YEAR = 525_600
# Late in the window one bp of BTC moves fair value more, so shrink size and widen the
# required edge as time runs out. Set LATE_SCALE=0 to keep the old fixed stake and edge.
LATE_SCALE = os.getenv("LATE_SCALE", "1") != "0"
MIN_STAKE = 1.0  # smallest stake the late-window scaling goes down to; re-check the venue minimum
ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / ("state_live.json" if LIVE else "state_paper.json")

# Dashboard edits are kept per mode, so paper experiments never carry into live.
MODE = "live" if LIVE else "paper"
SETTINGS_FILE = ROOT / "data" / f"settings_{MODE}.json"
settings = {"stake": STAKE, "max_daily": MAX_DAILY, "min_edge": MIN_EDGE, "late_scale": LATE_SCALE}


def check_settings(s):
    if not (1 <= s["stake"] <= s["max_daily"] <= 1000 and 0.01 <= s["min_edge"] <= 0.5):
        raise ValueError("Use 1 <= stake <= daily limit <= 1000 and edge from 1% to 50%.")


def save_settings(new):
    check_settings(new)
    SETTINGS_FILE.parent.mkdir(exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(new))
    settings.update(new)


try:
    _saved = {**settings, **json.loads(SETTINGS_FILE.read_text())}
    check_settings(_saved)
    settings.update(_saved)
except (OSError, ValueError, TypeError):
    pass
