from __future__ import annotations

import argparse
import logging

from airbyte.sync import sync_warehouse
from shared.settings import Settings


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Sync LXP through Airbyte into the warehouse")
    parser.add_argument("command", choices=("sync",))
    parser.parse_args(argv)
    tenants = sync_warehouse(Settings.load())
    print(f"warehouse tenants: {len(tenants)}")


if __name__ == "__main__":
    main()
