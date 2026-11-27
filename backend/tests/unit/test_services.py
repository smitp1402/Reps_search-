"""A missing database is a skip on a laptop and a failure in CI."""

import pytest

from tests.services import REQUIRE_SERVICES, unreachable


def test_unreachable_service_skips_by_default(monkeypatch) -> None:
    monkeypatch.delenv(REQUIRE_SERVICES, raising=False)

    with pytest.raises(pytest.skip.Exception):
        unreachable("PostgreSQL is not reachable")


def test_unreachable_service_fails_when_services_are_required(monkeypatch) -> None:
    monkeypatch.setenv(REQUIRE_SERVICES, "1")

    with pytest.raises(pytest.fail.Exception, match="PostgreSQL is not reachable"):
        unreachable("PostgreSQL is not reachable")
