from app import feed


def test_select_never_mixes_sources():
    feed.chainlink.clear()
    feed.binance.clear()
    feed.binance.update({1000: 1.0, 1001: 1.0})
    feed.chainlink.update({1001: 2.0})  # too short to cover the window
    assert feed.select(False, 1001) == "Binance" and feed.ticks == feed.binance
    assert feed.select(True, 1001) == "Chainlink" and feed.ticks == feed.chainlink
