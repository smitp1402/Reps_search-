"""What to do when PostgreSQL or Qdrant is not reachable during a test run.

On a developer machine the test is skipped, with a hint. In CI (REQUIRE_SERVICES=1)
it fails instead: a skipped leak test proves nothing, so a green run must mean that
the database tests really ran.
"""

import os
from typing import NoReturn

import pytest

REQUIRE_SERVICES = "REQUIRE_SERVICES"


def unreachable(message: str) -> NoReturn:
    if os.environ.get(REQUIRE_SERVICES) == "1":
        pytest.fail(f"{message} ({REQUIRE_SERVICES}=1, so this is a failure)")
    pytest.skip(message)
