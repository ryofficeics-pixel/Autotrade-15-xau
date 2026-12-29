import pytest

from autotrade15.costs import Costs
from autotrade15.market import Market
from conftest import bar, feed_m5_closes, minute_bars


def test_five_minutes_make_one_bar():
    m = Market()
    done = [m.add(b) for b in minute_bars(start=0, closes=[1, 2, 3, 4, 5])]
    assert done == [False] * 4 + [True]
    assert (m.bars[0].open, m.bars[0].high, m.bars[0].close) == (1, 5, 5)


def test_gap_closes_partial_bar():
    m = Market()
    m.add(bar(0, 1))
    assert m.add(bar(600, 2)) is True
    assert (len(m.bars), m.bars[0].time) == (1, 0)


def test_ema_seeded_with_sma():
    m = feed_m5_closes([1.0] * 12 + [14.0])
    assert m.ema(13)[-1] == pytest.approx(2.0)
    assert m.ema(13)[-2] is None


def test_atr_is_wilder():
    m = Market()
    for i in range(15):
        for minute in range(5):
            high = 12.0 if i == 14 else 11.0
            m.add(bar(i * 300 + minute * 60, 10.0, open=10.0, high=high, low=10.0))
    assert m.atr[12] is None and m.atr[13] == pytest.approx(1.0)
    assert m.atr[14] == pytest.approx(1.0 + (2.0 - 1.0) / 14)


def test_spread_uses_hourly_floor():
    assert Costs({0: 0.30}, 0.05, 0).spread(bar(0, 1, spread=0.1)) == 0.30


def test_round_trip_cost_per_ounce_and_multiplier():
    assert Costs({}, 0.05, 7, 100).round_trip_per_oz(bar(0, 1, spread=0.2)) == pytest.approx(0.37)
    assert Costs({}, 0.05, 7, 100, 2).round_trip_per_oz(bar(0, 1, spread=0.2)) == pytest.approx(0.74)
