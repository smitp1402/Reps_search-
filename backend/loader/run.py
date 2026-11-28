"""Data loader entry point. Runs once before the API starts, then exits.

Run with: python -m loader.run            (skips the work when the files did not change)
          python -m loader.run --force    (loads again in any case)

Exit code 0 means the data is ready. Any other code stops the API from starting.
"""

import argparse
import logging
import sys
from collections.abc import Sequence

import openai
import psycopg
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from app.core.config import ConfigurationError, Settings, load_settings
from app.db.connection import connect
from app.db.rls import apply_rls, ensure_app_role
from loader.embed import make_embedder
from loader.files import TableFileError
from loader.load import run_load
from loader.report import format_report
from loader.vector_store import VectorStore

logger = logging.getLogger("loader")

EXIT_OK = 0
EXIT_FAILED = 1
QDRANT_TIMEOUT_SECONDS = 30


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


def secure_database(connection: psycopg.Connection, settings: Settings) -> bool:
    """Create the API's limited account and switch row-level security on.

    Runs on every start, also when the data load itself is skipped, so a password
    changed in the settings takes effect. Returns False when no app account is set.
    """
    if not settings.uses_app_role:
        return False
    ensure_app_role(
        connection, settings.app_db_user, settings.app_db_password.get_secret_value()
    )
    apply_rls(connection, settings.app_db_user)
    connection.commit()
    return True


def main(argv: Sequence[str] | None = None) -> int:
    """The loader job: read the files, fill both databases, set up access rules.

    Returns an exit code, so Docker only starts the API after a successful load.
    """
    arguments = parse_arguments(argv)
    logging.basicConfig(level=logging.INFO, format="%(name)s %(levelname)s %(message)s")

    try:
        settings = load_settings()
        vector_store = VectorStore(
            QdrantClient(url=settings.qdrant_url, timeout=QDRANT_TIMEOUT_SECONDS),
            settings.qdrant_collection,
        )
        with connect(settings) as connection:
            result = run_load(
                connection,
                settings.data_dir,
                force=arguments.force,
                vector_store=vector_store,
                embedder=make_embedder(settings),
            )
            secured = secure_database(connection, settings)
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
    except (openai.OpenAIError, ResponseHandlingException, UnexpectedResponse) as error:
        logger.error(
            "Cannot load: embedding or vector store error (%s).", type(error).__name__
        )
        logger.debug("Service error detail", exc_info=error)
        return EXIT_FAILED

    logger.info(
        "Row-level security: %s.",
        "on, the API uses its own limited account"
        if secured
        else "off (set APP_DB_USER and APP_DB_PASSWORD to switch it on)",
    )
    if result.status == "skipped":
        logger.info("Input files did not change since the last load. Nothing to do.")
    else:
        logger.info("Load finished.\n%s", format_report(result.report))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
