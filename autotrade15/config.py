import tomllib
from dataclasses import MISSING, dataclass, fields


class ConfigError(Exception):
    pass


@dataclass
class Config:
    symbol: str
    server_time: str
    commission_per_lot: float
    oz_per_lot: float = 100.0
    capital: float = 400.0
    risk: float = 0.01
    slippage: float = 0.05
    db_path: str = "data/at15.db"
    port: int = 8015
    terminal_path: str | None = None


# key: (min, max)
RANGES = {"commission_per_lot": (0, 1000), "oz_per_lot": (0.01, 1000), "capital": (1, 10_000_000), "risk": (0.0001, 0.03), "slippage": (0, 5), "port": (1, 65535)}
TEXT = {"symbol", "server_time", "db_path", "terminal_path"}


def load(path) -> Config:
    try:
        with open(path, "rb") as file:
            data = tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error
    data.setdefault("server_time", "ny+7")
    known = {f.name for f in fields(Config)}
    for key in data:
        if key not in known:
            raise ConfigError(f"unknown setting {key}")
    for f in fields(Config):
        if f.default is MISSING and f.name not in data:
            raise ConfigError(f"missing setting {f.name} in {path}")
    for key, value in data.items():
        if key in TEXT:
            if not isinstance(value, str) or not value:
                raise ConfigError(f"{key} must be text")
        else:
            low, high = RANGES[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                raise ConfigError(f"{key} must be a number from {low} to {high}")
    if data["server_time"] != "ny+7":
        raise ConfigError('server_time must be "ny+7"')
    return Config(**data)
