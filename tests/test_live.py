import threading
from datetime import time
from pathlib import Path

import pytest

from autotrade15.config import Config
from autotrade15.costs import Costs
from autotrade15.engine import Engine
from autotrade15.feed import FeedError, Mt5Feed
from autotrade15.live import Runner
from autotrade15.models import Signal
from autotrade15.store import Store
from fake_mt5 import OFFSET, START, FakeMt5


class Always:
    id, tz = "always", "UTC"
    entry_from, entry_to, flat_at = time(0), time(23, 59), time(23, 59)

    def signal(self, m):
        return Signal(1, 1990.0, target_r=2.0)

    def should_exit(self, m, side):
        return False


def setup(mt5=None, db=":memory:", symbol="XAUUSD", min_warmup=0):
    mt5 = mt5 or FakeMt5()
    config = Config(symbol, "ny+7", 0.0, oz_per_lot=1)
    feed = Mt5Feed(config, mt5, now=lambda: mt5.now)
    store = Store(db)
    engine = Engine(store, [Always()], Costs({}, 0.05, 0, 1), 400, 0.01)
    return mt5, feed, store, Runner(feed, engine, store, now=lambda: mt5.now, min_warmup=min_warmup)


def test_unknown_symbol_lists_gold_symbols():
    _, feed, _, _ = setup(FakeMt5("XAUUSD-VIP"))
    with pytest.raises(FeedError, match="XAUUSD-VIP"):
        feed.connect()


def test_forming_bar_is_excluded_and_spread_is_in_usd():
    mt5, feed, _, _ = setup()
    mt5.add(n=3)
    feed.connect()
    bars = feed.history(None)
    assert [b.time for b in bars] == [START, START + 60]
    assert bars[0].spread == pytest.approx(0.30)
    assert [b.time for b in feed.history(START)] == [START + 60]
    assert [b.time for b in feed.history(None, 1)] == [START + 60]


def test_history_pages_past_one_chunk():
    mt5, feed, _, _ = setup()
    mt5.add(n=50002)
    assert len(feed.history(None)) == 50001
    assert len(feed.history(START + 60)) == 49999


def test_hourly_spread_is_the_median_by_utc_hour():
    mt5, feed, _, _ = setup()
    mt5.now = START + 3600
    mt5.ticks = [dict(time=START + OFFSET + i, bid=2000.0, ask=2000.0 + (0.2 if i % 100 else 0.4)) for i in range(1000)]
    assert feed.hourly_spread() == {8: pytest.approx(0.2)}


def live(mt5, runner, minutes):
    for _ in range(minutes):
        mt5.add()
        runner.step()


def test_live_opens_a_trade():
    mt5, _, store, runner = setup()
    mt5.add(n=2)
    runner.warmup()
    live(mt5, runner, 10)
    assert len(store.trades()) == 1 and runner.status()["clock_ok"] is True


def test_warmup_never_trades():
    mt5, _, store, runner = setup()
    mt5.add(n=60)
    runner.warmup()
    assert store.trades() == []


def test_wrong_server_time_blocks_entries():
    mt5, _, store, runner = setup(FakeMt5(offset=OFFSET + 3600))
    mt5.add(n=2)
    runner.warmup()
    live(mt5, runner, 20)
    assert store.trades() == [] and runner.status()["clock_ok"] is False
    assert "server_time" in runner.status()["error"]


def test_stale_bars_do_not_open_trades():
    mt5, _, store, runner = setup()
    mt5.add(n=2)
    runner.warmup()
    mt5.add(n=10)
    mt5.now += 600
    mt5.offset = OFFSET
    runner.feed.clock_ok = lambda: True
    runner.step()
    assert store.trades() == []


def test_restart_resumes_position_without_duplicate(tmp_path):
    db = str(tmp_path / "a.db")
    mt5, _, store, runner = setup(db=db)
    mt5.add(n=2)
    runner.warmup()
    live(mt5, runner, 10)
    assert store.trades()[0].status == "OPEN"
    mt5.add(n=30)
    mt5.add(low=1980, n=1)  # stop is crossed while the program is off
    mt5.add(n=5)
    mt5, _, store, runner = setup(mt5, db=db)
    runner.warmup()
    live(mt5, runner, 10)
    trades = store.trades()
    assert len(trades) == 1 and trades[0].exit_reason == "STOP"


def test_disconnect_sets_error_and_next_step_recovers():
    mt5, _, _, runner = setup()
    mt5.add(n=2)
    mt5.down = True
    runner.step()
    assert runner.status()["connected"] is False and runner.status()["error"]
    mt5.down = False
    live(mt5, runner, 3)
    assert runner.status()["connected"] is True and runner.status()["error"] is None


def test_no_order_functions_in_package():
    assert not any("order_send" in p.read_text() for p in Path("autotrade15").rglob("*.py"))


def test_short_history_is_not_accepted_as_warm():
    mt5, _, _, runner = setup(min_warmup=100)
    mt5.add(n=20)
    runner.step()
    assert not runner.warm and "history" in runner.status()["error"] and runner.engine.market.bars == []
    mt5.add(n=200)
    runner.step()
    assert runner.warm and runner.status()["error"] is None


def test_spread_is_measured_without_holding_the_lock():
    mt5, feed, _, runner = setup()
    mt5.add(n=2)
    seen = []

    def measure():
        other = threading.Thread(target=lambda: seen.append(runner.lock.acquire(timeout=1) and (runner.lock.release() or True)))
        other.start()
        other.join()
        return {8: 0.4}

    feed.hourly_spread = measure
    runner.step()
    assert seen == [True] and runner.engine.costs.hourly_spread == {8: 0.4}


def test_spread_failure_is_reported_and_trading_continues():
    mt5, feed, store, runner = setup()
    mt5.add(n=2)
    feed.hourly_spread = lambda: 1 / 0
    live(mt5, runner, 10)
    assert len(store.trades()) == 1 and "ZeroDivisionError" in runner.status()["note"]


def test_empty_spread_is_retried_rarely_and_warned():
    mt5, feed, _, runner = setup()
    mt5.add(n=2)
    calls = []
    feed.hourly_spread = lambda: calls.append(1) or {}
    live(mt5, runner, 5)
    assert len(calls) == 1 and "bar spreads" in runner.status()["note"]
    live(mt5, runner, 10)
    assert len(calls) == 2
