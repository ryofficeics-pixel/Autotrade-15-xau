from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def server_to_utc(ts: int, server_time: str = "ny+7") -> int:
    """MT5 stamps are broker wall-clock time written as if it were UTC."""
    if server_time != "ny+7":
        raise ValueError(f"unsupported server_time {server_time!r}")
    wall = datetime.fromtimestamp(ts - 7 * 3600, timezone.utc).replace(tzinfo=ZoneInfo("America/New_York"))
    return int(wall.timestamp())


def local(ts: int, tz: str) -> datetime:
    return datetime.fromtimestamp(ts, ZoneInfo(tz))
