import argparse
import sys
import threading
import time
import webbrowser

from .config import ConfigError, load
from .costs import Costs
from .engine import Engine
from .feed import Mt5Feed
from .live import Runner
from .server import serve, state
from .store import Store
from .strategies import all_strategies


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.toml")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    try:
        config = load(args.config)
    except ConfigError as error:
        sys.exit(f"Config error: {error}")
    feed = Mt5Feed(config)
    costs = Costs({}, config.slippage, config.commission_per_lot, config.oz_per_lot)
    # The port is taken before the database is opened, so only one copy can ever trade it.
    app = {}
    try:
        server = serve(lambda sid: state(app["store"], app["runner"], app["strategies"], sid), config.port)
    except OSError:
        sys.exit(f"AUTOTRADE 15 is already running (port {config.port} is taken): http://127.0.0.1:{config.port}")
    store = app["store"] = Store(config.db_path)
    strategies = app["strategies"] = all_strategies()
    engine = Engine(store, strategies, costs, config.capital, config.risk)
    runner = app["runner"] = Runner(feed, engine, store)

    def loop():
        while True:
            runner.step()
            time.sleep(5)

    threading.Thread(target=loop, daemon=True).start()
    url = f"http://127.0.0.1:{config.port}"
    print(f"AUTOTRADE 15 (paper only): {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
