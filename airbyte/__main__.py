from __future__ import annotations

import argparse
import logging

from airbyte.sync import sync_warehouse
from shared.config.settings import Settings


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Sync LXP through Airbyte into the warehouse")
    parser.add_argument("command", choices=("sync",))
    parser.add_argument("--resume-job", type=int, help="Resume waiting for an existing Airbyte sync job")
    args = parser.parse_args(argv)
    if args.resume_job is not None and args.resume_job < 1:
        parser.error("--resume-job must be a positive job ID")
    tenants = sync_warehouse(Settings.load(), args.resume_job)
    print(f"warehouse tenants: {len(tenants)}")


if __name__ == "__main__":
    main()
