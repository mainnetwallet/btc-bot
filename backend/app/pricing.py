"""Fair value of the Up outcome under 60s TWAP settlement."""
import math
import statistics

from .config import TWAP_N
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
