"""Fair value of the Up outcome under 60s TWAP settlement."""
import math
import statistics

from .config import MIN_PER_YEAR, TWAP_N
from .feed import ticks


def twap_seconds(boundary):
    # Observed sampling window ends about 2s before the boundary (community finding).
    return range(boundary - TWAP_N - 1, boundary - 1)


def strike(start):
    vals = [ticks[s] for s in twap_seconds(start) if s in ticks]
    return statistics.fmean(vals) if len(vals) >= TWAP_N - 3 else None


def fair_up(now_s, k, end, vol):
    """P(final 60s TWAP >= price to beat)."""
    spot = ticks[now_s]
    secs = twap_seconds(end)
    known = [ticks.get(s, spot) for s in secs if s <= now_s]
    m = TWAP_N - len(known)
    mean = (sum(known) + m * spot) / TWAP_N
    var_s = vol ** 2 / 31_536_000
    if m == TWAP_N:   # averaging has not started yet
        var = var_s * ((secs[0] - now_s) + (m - 1) * (2 * m - 1) / (6 * m))
    else:             # only the remaining samples are random
        var = var_s * m * (m + 1) * (2 * m + 1) / (6 * TWAP_N ** 2)
    if var <= 0:
        return 1.0 if mean >= k else 0.0
    return statistics.NormalDist().cdf((mean - k) / (spot * math.sqrt(var)))


def tick_value(vol, mins_left, z=0.0):
    """Change in P(up) for a 1 bp move in BTC: phi(z) * 1e-4 / (sigma * sqrt(tau))."""
    sd = vol * math.sqrt(mins_left / MIN_PER_YEAR)
    return math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * 1e-4 / sd


def late_scale(mins_left, ref=15.0, floor=0.25):
    """Factor in [floor, 1] to shrink size by (and divide the required edge by).

    At z=0 tick_value grows like 1/sqrt(tau), so tick_value(ref) / tick_value(mins_left)
    equals sqrt(mins_left / ref) whatever the vol is.
    """
    if mins_left <= 0:
        return floor
    return max(floor, min(1.0, math.sqrt(mins_left / ref)))


def vol_from_ticks(prices, now, window=30, min_returns=20):
    """Annualised realized vol from 1-minute closes taken out of a 1s tick dict.

    Returns None when there is not enough history, so the caller can fall back.
    """
    last_min = int(now // 60) * 60
    closes = []
    for m in range(window + 1):
        t = last_min - 60 * m
        closes.append(next((prices[s] for s in range(t - 1, t - 6, -1) if s in prices), None))
    closes.reverse()
    # Only use returns between two consecutive minutes; a gap would inflate the variance.
    rets = [math.log(b / a) for a, b in zip(closes, closes[1:]) if a and b]
    if len(rets) < min_returns:
        return None
    return statistics.stdev(rets) * math.sqrt(MIN_PER_YEAR)
