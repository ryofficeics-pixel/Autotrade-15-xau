import json
import sqlite3
import threading
import urllib.request

import pytest

from autotrade15.server import serve, state
from autotrade15.store import Position, Store
from autotrade15.strategies import all_strategies
from autotrade15.engine import Engine
from autotrade15.costs import Costs
from autotrade15.live import Runner
from conftest import epoch


def make(n):
    store = Store(":memory:")
    for i in range(n):
        store.save(Position(None, "pullback", 1, f"day{i}", "CLOSED", 0.1, 2000, 1990, None, epoch(2026, 3, 3, 8), epoch(2026, 3, 3, 9) + i, 2010, "TARGET", 1.0, 1.0))
    store.log(1, "MIN_LOT", "pullback")
    engine = Engine(store, all_strategies(), Costs({}, 0.05, 0, 1), 400, 0.01)
    return store, Runner(None, engine, store)


def test_state_lists_six_strategies_with_enough_flag():
    store, runner = make(100)
    data = state(store, runner, all_strategies(), "pullback")
    rows = {r["id"]: r for r in data["strategies"]}
    assert len(rows) == 6 and rows["pullback"]["enough"] and not rows["orb"]["enough"]
    assert (rows["pullback"]["trades"], rows["pullback"]["equity"], rows["pullback"]["skipped_min_lot"]) == (100, 500, 1)
    assert len(data["trades"]) == 100 and data["bars"] == [] and data["status"]["connected"] is False
    json.dumps(data)


def test_server_is_local_only_and_serves_page_and_state():
    store, runner = make(1)
    srv = serve(lambda sid: state(store, runner, all_strategies(), sid), 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        assert srv.server_address[0] == "127.0.0.1"
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        assert b"AUTOTRADE 15" in urllib.request.urlopen(base + "/").read()
        assert len(json.load(urllib.request.urlopen(base + "/api/state?strategy=orb"))["strategies"]) == 6
        request = urllib.request.Request(base + "/api/state", headers={"Host": "evil.example"})
        try:
            urllib.request.urlopen(request)
            raise AssertionError("foreign Host accepted")
        except urllib.error.HTTPError as error:
            assert error.code == 403
    finally:
        srv.shutdown()
        srv.server_close()


def test_a_second_copy_cannot_take_the_port():
    srv = serve(lambda sid: {}, 0)
    try:
        assert srv.allow_reuse_address is False
        with pytest.raises(OSError):
            serve(lambda sid: {}, srv.server_address[1])
    finally:
        srv.server_close()


def test_database_refuses_a_second_trade_on_the_same_day():
    store, _ = make(1)
    duplicate = store.trades()[0]
    duplicate.id = None
    with pytest.raises(sqlite3.IntegrityError):
        store.save(duplicate)
