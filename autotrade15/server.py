import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .stats import summary

PAGE = Path(__file__).parent / "web" / "index.html"
ENOUGH = 100


def state(store, runner, strategies, strategy_id: str | None) -> dict:
    with runner.lock:
        rows = []
        for s in strategies:
            trades = store.trades(s.id)
            stats = summary(trades)
            position = store.open_position(s.id)
            rows.append(dict(id=s.id, trades=stats["trades"], mean_r=stats["mean_r"], net_r=sum(t.r for t in trades if t.r is not None),
                             profit_factor=stats["profit_factor"], max_dd_r=stats["max_dd_r"], equity=runner.engine.equity(s.id),
                             open=vars(position) if position else None, enough=stats["trades"] >= ENOUGH, skipped_min_lot=store.count("MIN_LOT", s.id)))
        selected = strategy_id if strategy_id in {s.id for s in strategies} else strategies[0].id
        bars = [dict(time=b.time, open=b.open, high=b.high, low=b.low, close=b.close) for b in runner.engine.market.bars[-500:]]
        return dict(status=runner.status(), selected=selected, strategies=rows, bars=bars,
                    trades=[vars(t) for t in store.trades(selected)[-200:]], events=store.events(30))


class Server(ThreadingHTTPServer):
    # On Windows address reuse lets a second copy bind the same port and trade the same database.
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def serve(state_fn, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            # A web page elsewhere must not reach this through a rebound DNS name.
            if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
                return self.send(403, "text/plain", b"forbidden")
            url = urlparse(self.path)
            if url.path == "/":
                return self.send(200, "text/html; charset=utf-8", PAGE.read_bytes())
            if url.path == "/api/state":
                data = state_fn(parse_qs(url.query).get("strategy", [None])[0])
                return self.send(200, "application/json", json.dumps(data).encode())
            self.send(404, "text/plain", b"not found")

        def send(self, code, kind, body):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return Server(("127.0.0.1", port), Handler)
