import argparse
import sys
import threading
import time
import webbrowser

from .config import ConfigError, load
from .costs import Costs
from .engine import Engine
from .feed import FeedError, Mt5Feed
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
    store = Store(config.db_path)
    strategies = all_strategies()
    engine = Engine(store, strategies, costs, config.capital, config.risk)
    runner = Runner(feed, engine, store)
    server = serve(lambda sid: state(store, runner, strategies, sid), config.port)

    def loop():
        while True:
            try:
                if not costs.hourly_spread:
                    with runner.lock:
                        costs.hourly_spread.update(feed.hourly_spread())
            except FeedError:
                pass  # step() reports the same problem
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
