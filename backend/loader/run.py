"""Data loader entry point. Runs once before the API starts, then exits.

Run with: python -m loader.run            (skips the work when the files did not change)
          python -m loader.run --force    (loads again in any case)

Exit code 0 means the data is ready. Any other code stops the API from starting.
"""

import argparse
import logging
import sys
from collections.abc import Sequence

import psycopg

from app.config import ConfigurationError, load_settings
from app.db import connect
from loader.files import TableFileError
from loader.load import run_load
from loader.report import format_report

logger = logging.getLogger("loader")

EXIT_OK = 0
EXIT_FAILED = 1


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load the provided data into the databases."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="load again even when the files did not change",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = parse_arguments(argv)
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s %(message)s")

    try:
        settings = load_settings()
        with connect(settings) as connection:
            result = run_load(connection, settings.data_dir, force=arguments.force)
    except ConfigurationError as error:
        logger.error("Cannot load: the configuration is not valid.\n%s", error)
        return EXIT_FAILED
    except TableFileError as error:
        logger.error("Cannot load: %s", error)
        return EXIT_FAILED
    except psycopg.Error as error:
        logger.error("Cannot load: database error (%s).", type(error).__name__)
        logger.debug("Database error detail", exc_info=error)
        return EXIT_FAILED

    if result.status == "skipped":
        logger.info("Input files did not change since the last load. Nothing to do.")
    else:
        logger.info("Load finished.\n%s", format_report(result.report))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
