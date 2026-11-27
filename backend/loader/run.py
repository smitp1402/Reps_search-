"""Data loader entry point. Runs once before the API starts, then exits.

Run with: python -m loader.run

Placeholder: real loading (tables, then content) is added in the next steps.
The service already exists so that the start order is right from the beginning:
databases -> loader -> API -> frontend.
"""

import logging
import sys

logger = logging.getLogger("loader")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s %(message)s")
    logger.info("Nothing to load yet. The loader is a placeholder in this step.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
