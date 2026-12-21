from __future__ import annotations

import argparse
import logging

from shared.config.settings import Settings
from worker.service import run_batch, serve


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="LXP analytics worker")
    parser.add_argument("command", choices=("batch", "serve"))
    args = parser.parse_args(argv)
    settings = Settings.load()
    if args.command == "batch":
        run_batch(settings)
        return
    serve(settings)


if __name__ == "__main__":
    main()
