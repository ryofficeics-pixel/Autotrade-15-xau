import sqlite3
import threading
from dataclasses import asdict, dataclass, fields
from pathlib import Path


@dataclass
class Position:
    id: int | None
    strategy: str
    side: int
    day: str
    status: str  # OPEN | CLOSED
    lots: float
    entry: float
    stop: float
    target: float | None
    opened_at: int
    closed_at: int | None = None
    exit_price: float | None = None
    exit_reason: str | None = None  # STOP | TARGET | TIME | SIGNAL
    pnl: float = 0.0
    r: float | None = None
    cost_r: float = 0.0  # round-trip cost at entry, in R


COLUMNS = [f.name for f in fields(Position) if f.name != "id"]


class Store:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(f"""
            CREATE TABLE IF NOT EXISTS positions (id INTEGER PRIMARY KEY, {", ".join(COLUMNS)});
            CREATE UNIQUE INDEX IF NOT EXISTS one_trade_per_day ON positions (strategy, day);
            CREATE TABLE IF NOT EXISTS events (ts INTEGER, code TEXT, detail TEXT);
            CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
        """)

    def _all(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def save(self, position: Position) -> None:
        values = asdict(position)
        args = [values[c] for c in COLUMNS]
        with self.lock:
            if position.id is None:
                position.id = self.db.execute(f"INSERT INTO positions ({', '.join(COLUMNS)}) VALUES ({', '.join('?' * len(COLUMNS))})", args).lastrowid
            else:
                self.db.execute(f"UPDATE positions SET {', '.join(c + ' = ?' for c in COLUMNS)} WHERE id = ?", [*args, position.id])

    def trades(self, strategy: str | None = None) -> list[Position]:
        sql, args = "SELECT * FROM positions", ()
        if strategy:
            sql, args = sql + " WHERE strategy = ?", (strategy,)
        return [Position(**dict(row)) for row in self._all(sql + " ORDER BY id", *args)]

    def open_position(self, strategy: str) -> Position | None:
        rows = self._all("SELECT * FROM positions WHERE strategy = ? AND status = 'OPEN'", strategy)
        return Position(**dict(rows[0])) if rows else None

    def traded_on(self, strategy: str, day: str) -> bool:
        return bool(self._all("SELECT 1 FROM positions WHERE strategy = ? AND day = ? LIMIT 1", strategy, day))

    def closed_pnl(self, strategy: str) -> float:
        return self._all("SELECT COALESCE(SUM(pnl), 0) FROM positions WHERE strategy = ? AND status = 'CLOSED'", strategy)[0][0]

    def log(self, ts: int, code: str, detail: str) -> None:
        self._all("INSERT INTO events VALUES (?, ?, ?)", ts, code, detail)

    def events(self, limit: int) -> list[dict]:
        return [dict(row) for row in self._all("SELECT * FROM events ORDER BY rowid DESC LIMIT ?", limit)]

    def count(self, code: str, detail: str) -> int:
        return self._all("SELECT COUNT(*) FROM events WHERE code = ? AND detail = ?", code, detail)[0][0]

    def meta(self, key: str) -> str | None:
        rows = self._all("SELECT value FROM meta WHERE key = ?", key)
        return rows[0][0] if rows else None

    def set_meta(self, key: str, value) -> None:
        self._all("INSERT INTO meta VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", key, str(value))
