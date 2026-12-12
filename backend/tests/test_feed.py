from app import feed


def test_select_never_mixes_sources():
    feed.chainlink.clear()
    feed.binance.clear()
    feed.binance.update({1000: 1.0, 1001: 1.0})
    feed.chainlink.update({1001: 2.0})  # too short to cover the window
    assert feed.select(False, 1001) == "Binance" and feed.ticks == feed.binance
    assert feed.select(True, 1001) == "Chainlink" and feed.ticks == feed.chainlink


def test_only_chainlink_points_are_stored():
    feed.chainlink.clear()
    now = int(__import__("time").time()) * 1000
    point = {"timestamp": now, "value": 1.0, "full_accuracy_value": "2.5"}
    frame = {"channel": "price.crypto", "payload": {**point, "source": "pyth"}}
    feed.on_message(frame)
    assert not feed.chainlink
    feed.on_message({"channel": "price.crypto", "payload": {"source": "chainlink", "data": [point]}})
    assert feed.chainlink == {now // 1000: 2.5}
