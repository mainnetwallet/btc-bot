from app.feed import ticks
from app.pricing import fair_up, strike


def test_flat_and_lead():
    ticks.clear()
    ticks.update({s: 100_000.0 for s in range(1000)})
    assert strike(100) == 100_000.0
    assert abs(fair_up(500, 100_000, 900, 0.5) - 0.5) < 1e-9
    ticks[500] = 100_100.0
    assert fair_up(500, 100_000, 900, 0.5) > 0.6
