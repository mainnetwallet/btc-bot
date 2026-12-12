from app.feed import ticks
import math
import random

from app.pricing import fair_up, late_scale, strike, tick_value, vol_from_ticks


def test_flat_and_lead():
    ticks.clear()
    ticks.update({s: 100_000.0 for s in range(1000)})
    assert strike(100) == 100_000.0
    assert abs(fair_up(500, 100_000, 900, 0.5) - 0.5) < 1e-9
    ticks[500] = 100_100.0
    assert fair_up(500, 100_000, 900, 0.5) > 0.6


def test_tick_value_matches_guide():
    # Guide page 02: 1 bp of BTC is worth ~1.6c at 14 min left and ~8.2c at 30 s (50% vol).
    assert abs(tick_value(0.50, 14) - 0.016) < 0.001
    assert abs(tick_value(0.50, 0.5) - 0.082) < 0.001
    assert abs(tick_value(0.50, 5) - 0.026) < 0.001


def test_late_scale_tracks_tick_value():
    assert late_scale(15) == 1.0 and late_scale(20) == 1.0
    assert late_scale(0) == 0.25 and late_scale(0.1) == 0.25
    for m in (10, 5, 2):
        ratio = tick_value(0.5, 15) / tick_value(0.5, m)
        assert abs(late_scale(m) - ratio) < 1e-9
    assert late_scale(9) > late_scale(5) > late_scale(1)


def test_vol_from_ticks_recovers_sigma():
    random.seed(1)
    sigma = 0.60
    step = sigma * math.sqrt(1 / 525_600)  # one-minute log-return sd
    now, price, prices = 1_000_000 * 60, 100_000.0, {}
    for m in range(-90, 1):  # a price every second inside each minute
        price *= math.exp(random.gauss(0, step))
        for s in range(60):
            prices[now + m * 60 - 60 + s] = price
    est = vol_from_ticks(prices, now, window=60)
    assert est is not None and abs(est - sigma) / sigma < 0.3


def test_vol_from_ticks_needs_history():
    assert vol_from_ticks({}, 1_000_000 * 60) is None
    assert vol_from_ticks({1_000_000 * 60 - 1: 100.0}, 1_000_000 * 60) is None
