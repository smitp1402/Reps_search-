"""Application errors and the handlers that turn them into the standard envelope."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas import ApiEnvelope

logger = logging.getLogger(__name__)

INVALID_REQUEST_MESSAGE = "The request is not valid. A 'query' text field is required."
UNEXPECTED_ERROR_MESSAGE = "Something went wrong. Please try again."


class InvalidQueryError(Exception):
    """The query text failed a rule (empty, too long). The message is safe to show the user."""


def envelope_response(status_code: int, message: str) -> JSONResponse:
    body = ApiEnvelope[None](success=False, data=None, error=message)
    return JSONResponse(status_code=status_code, content=body.model_dump())


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(InvalidQueryError)
    async def handle_invalid_query(
        _request: Request, error: InvalidQueryError
    ) -> JSONResponse:
        return envelope_response(422, str(error))

    @app.exception_handler(RequestValidationError)
    async def handle_validation(
        _request: Request, error: RequestValidationError
    ) -> JSONResponse:
        logger.info("Rejected request: %s", error.errors())
        return envelope_response(422, INVALID_REQUEST_MESSAGE)

    @app.exception_handler(Exception)
    async def handle_unexpected(_request: Request, error: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=error)
        return envelope_response(500, UNEXPECTED_ERROR_MESSAGE)
