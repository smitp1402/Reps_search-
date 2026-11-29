"""Application errors and the handlers that turn them into the standard envelope."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.schemas import ApiEnvelope

logger = logging.getLogger(__name__)

INVALID_REQUEST_MESSAGE = "The request is not valid. A 'query' text field is required."
UNEXPECTED_ERROR_MESSAGE = "Something went wrong. Please try again."


class InvalidQueryError(Exception):
    """The query text failed a rule (empty, too long). The message is safe to show the user."""


class AccessError(Exception):
    """No user was given (401) or the user may not use the system (403)."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class NotFoundError(Exception):
    """The thing asked for does not exist, or this user may not see it."""


class ServiceError(Exception):
    """A part of the system cannot do this now. The message is safe to show."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class TooManyRequestsError(Exception):
    """The user sent too many searches in a short time."""


def describe_validation(error: RequestValidationError) -> str:
    """One short line per wrong field: its name and what is wrong. Never the value."""
    problems = []
    for problem in error.errors():
        name = str(problem["loc"][-1]) if problem["loc"] else "request"
        problems.append(f"{name}: {problem['msg']}")
    return "Not saved. " + "; ".join(problems) + "."


def envelope_response(status_code: int, message: str) -> JSONResponse:
    body = ApiEnvelope[None](success=False, data=None, error=message)
    return JSONResponse(status_code=status_code, content=body.model_dump())


def register_error_handlers(app: FastAPI) -> None:
    """Turns every error into the same reply shape, without internal details."""

    @app.exception_handler(InvalidQueryError)
    async def handle_invalid_query(
        _request: Request, error: InvalidQueryError
    ) -> JSONResponse:
        return envelope_response(422, str(error))

    @app.exception_handler(AccessError)
    async def handle_access(_request: Request, error: AccessError) -> JSONResponse:
        return envelope_response(error.status_code, str(error))

    @app.exception_handler(NotFoundError)
    async def handle_not_found(_request: Request, error: NotFoundError) -> JSONResponse:
        return envelope_response(404, str(error))

    @app.exception_handler(ServiceError)
    async def handle_service(_request: Request, error: ServiceError) -> JSONResponse:
        return envelope_response(error.status_code, str(error))

    @app.exception_handler(TooManyRequestsError)
    async def handle_too_many(
        _request: Request, error: TooManyRequestsError
    ) -> JSONResponse:
        return envelope_response(429, str(error))

    @app.exception_handler(RequestValidationError)
    async def handle_validation(
        _request: Request, error: RequestValidationError
    ) -> JSONResponse:
        logger.info("Rejected request: %s", describe_validation(error))
        if _request.url.path.endswith("/search"):
            return envelope_response(422, INVALID_REQUEST_MESSAGE)
        return envelope_response(422, describe_validation(error))

    @app.exception_handler(Exception)
    async def handle_unexpected(_request: Request, error: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=error)
        return envelope_response(500, UNEXPECTED_ERROR_MESSAGE)
