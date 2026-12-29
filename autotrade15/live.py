import threading
import time

from .feed import FeedError

WARMUP = 15_000
FRESH = 120  # only bars this recent may open trades


class Runner:
    def __init__(self, feed, engine, store, now=time.time):
        self.feed, self.engine, self.store, self.now = feed, engine, store, now
        self.lock = threading.RLock()
        self.last = None
        self.warm = False
        self._status = dict(connected=False, last_bar=None, clock_ok=None, error=None)

    def status(self) -> dict:
        return dict(self._status)

    def warmup(self) -> None:
        """Load history without trading; only manage what was open, from where the last run stopped."""
        saved = self.store.meta("cursor")
        cursor = int(saved) if saved else None
        bars = self.feed.history(None, WARMUP)
        if cursor is not None and bars and cursor < bars[0].time:
            bars = self.feed.history(cursor - WARMUP * 60)
        for bar in bars:
            self.engine.on_bar(bar, allow_entry=False, manage=cursor is not None and bar.time > cursor)
            self.last = bar.time
        if self.last is not None:
            self.store.set_meta("cursor", max(self.last, cursor or 0))
        self.warm = True

    def step(self) -> None:
        with self.lock:
            try:
                if not self._status["connected"]:
                    self.feed.connect()
                if not self.warm:
                    self.warmup()
                clock = self.feed.clock_ok()
                for bar in self.feed.history(self.last):
                    fresh = self.now() - (bar.time + 60) <= FRESH
                    self.engine.on_bar(bar, allow_entry=fresh and clock is True)
                    self.last = bar.time
                    self.store.set_meta("cursor", bar.time)
                wrong = "broker time does not match the server_time setting: no new entries" if clock is False else None
                self._status.update(connected=True, last_bar=self.last, clock_ok=clock, error=wrong)
            except FeedError as error:
                self._status.update(connected=False, error=str(error))
            except Exception as error:  # keep the loop alive and show what broke
                self._status.update(connected=False, error=f"{type(error).__name__}: {error}")
