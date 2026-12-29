import pytest

from autotrade15.strategies.ema_trend import EmaTrend
from autotrade15.strategies.pullback import Pullback
from autotrade15.strategies.squeeze import Squeeze
from conftest import FakeMarket, bar


def candle(o, h, l, c):
    return bar(0, c, open=o, high=h, low=l)


def flat(n, price=100.0):
    return [candle(price, price + 1, price - 1, price) for _ in range(n)]


UP = {13: 103.0, 21: [99.0, 102.0], 50: 100.0, 200: 90.0}


@pytest.mark.parametrize("e21,e50,e200,side,stop", [([99.0, 102.0], 100.0, 90.0, 1, 98.0), ([101.0, 98.0], 100.0, 110.0, -1, 102.0)])
def test_ema_trend_fires_only_on_change(e21, e50, e200, side, stop):
    m = FakeMarket(flat(2), 1.0, {21: e21, 50: e50, 200: e200})
    s = EmaTrend().signal(m)
    assert (s.side, s.stop, s.target_r, s.target_usd) == (side, stop, None, None)


def test_ema_trend_already_true_is_none():
    assert EmaTrend().signal(FakeMarket(flat(2), 1.0, {21: 102.0, 50: 100.0, 200: 90.0})) is None


def test_ema_trend_exit_when_condition_false():
    m = FakeMarket(flat(1), 1.0, {21: 95.0, 50: 100.0, 200: 90.0})
    assert EmaTrend().should_exit(m, 1) and EmaTrend().should_exit(m, -1)
    m = FakeMarket(flat(1), 1.0, {21: 102.0, 50: 100.0, 200: 90.0})
    assert not EmaTrend().should_exit(m, 1)


def pull(last, e21, e50, e200):
    return FakeMarket(flat(4, 103.0) + [last], 1.0, {21: e21, 50: e50, 200: e200})


def test_pullback_long():
    s = Pullback().signal(pull(candle(100.5, 102.0, 99.5, 101.5), 102.0, 100.0, 90.0))
    assert (s.side, s.target_r) == (1, 2.0) and s.stop == pytest.approx(99.4)


def test_pullback_short():
    m = FakeMarket(flat(4, 97.0) + [candle(99.5, 100.5, 98.0, 98.5)], 1.0, {21: 98.0, 50: 100.0, 200: 110.0})
    s = Pullback().signal(m)
    assert s.side == -1 and s.stop == pytest.approx(100.6)


def test_pullback_needs_bullish_close():
    assert Pullback().signal(pull(candle(101.5, 102.0, 99.5, 100.5), 102.0, 100.0, 90.0)) is None


def squeeze(n_since, e21=102.0, e50=100.0, last=None):
    bars = flat(19, 103.0) + [last or candle(101.0, 102.0, 99.5, 101.5)]
    e13 = [e21 + 5] * 20
    e13[-1 - n_since] = e21 + 0.05
    return FakeMarket(bars, 1.0, {13: e13, 21: e21, 50: e50})


def test_squeeze_long():
    s = Squeeze().signal(squeeze(11))
    assert (s.side, s.target_usd, s.target_r) == (1, 5.0, None) and s.stop == pytest.approx(99.4)


def test_squeeze_short():
    s = Squeeze().signal(squeeze(0, e21=98.0, last=candle(99.0, 100.5, 98.0, 98.5)))
    assert s.side == -1 and s.stop == pytest.approx(104.1)


def test_squeeze_needs_recent_squeeze():
    assert Squeeze().signal(squeeze(12)) is None


def test_no_signal_before_indicators_exist():
    m = FakeMarket(flat(5), None, {13: None, 21: None, 50: None, 200: None})
    assert [c().signal(m) for c in (EmaTrend, Pullback, Squeeze)] == [None] * 3
