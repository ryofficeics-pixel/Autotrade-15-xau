import pytest

from autotrade15.clock import server_to_utc
from autotrade15.config import ConfigError, load
from conftest import epoch


def test_server_time_follows_new_york_dst():
    assert server_to_utc(epoch(2026, 1, 15, 10), "ny+7") == epoch(2026, 1, 15, 8)
    assert server_to_utc(epoch(2026, 7, 15, 10), "ny+7") == epoch(2026, 7, 15, 7)


def test_missing_commission_is_refused(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('symbol="XAUUSD"\n')
    with pytest.raises(ConfigError, match="commission_per_lot"):
        load(p)


def test_config_reads_cent_account(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('symbol="XAUUSDc"\ncommission_per_lot=0\noz_per_lot=1\n')
    config = load(p)
    assert (config.oz_per_lot, config.capital, config.server_time) == (1, 400.0, "ny+7")


@pytest.mark.parametrize("text,key", [('symbol="X"\ncommission_per_lot="a"\n', "commission_per_lot"), ('symbol="X"\ncommission_per_lot=0\noz_per_lots=1\n', "oz_per_lots")])
def test_bad_values_are_refused(tmp_path, text, key):
    p = tmp_path / "c.toml"
    p.write_text(text)
    with pytest.raises(ConfigError, match=key):
        load(p)
