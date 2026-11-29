"""The API's database account: the limited one when set, a loud warning without it,
and no start at all when it has no account it may use."""

import logging

import pytest
from pydantic import SecretStr

from app.core.config import ConfigurationError, Settings
from app.db.connection import check_api_account


def settings(**overrides) -> Settings:
    return Settings(_env_file=None, ai_mode="fake", **overrides)


def test_limited_account_is_used_without_warning(caplog):
    with caplog.at_level(logging.WARNING):
        check_api_account(
            settings(
                app_db_user="reps_app",
                app_db_password=SecretStr("app-secret"),
                postgres_password=None,
            )
        )

    assert caplog.records == []


def test_owner_account_only_gives_a_loud_warning(caplog):
    with caplog.at_level(logging.WARNING):
        check_api_account(settings(postgres_password=SecretStr("owner-secret")))

    message = caplog.text
    assert "Row-level security is off" in message
    assert "APP_DB_USER" in message
    assert "owner-secret" not in message


@pytest.mark.parametrize("owner_password", [None, SecretStr(""), SecretStr("  ")])
def test_no_usable_account_stops_the_start(owner_password):
    with pytest.raises(ConfigurationError) as error:
        check_api_account(settings(postgres_password=owner_password))

    assert "APP_DB_USER and APP_DB_PASSWORD" in str(error.value)
