"""Refuse a too-big request body on one path before the app reads it.

FastAPI parses an upload into memory or a temporary file before the route runs, so a
size check inside the route comes too late. This guard runs first: it refuses a
declared length over the limit at once, and stops a body without a length (or with a
wrong one) as soon as more bytes arrive than allowed.
"""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import envelope_response

TOO_BIG_MESSAGE = "The recording is too long. Please ask a shorter question."
BAD_LENGTH_MESSAGE = "The request size is not valid."


class BodyTooBig(Exception):
    """More bytes arrived than the limit allows."""


class BodySizeLimit:
    def __init__(self, app: ASGIApp, path: str, max_bytes: int) -> None:
        self.app = app
        self.path = path
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != self.path:
            await self.app(scope, receive, send)
            return

        declared = _declared_length(scope)
        if declared == "invalid":
            await envelope_response(400, BAD_LENGTH_MESSAGE)(scope, receive, send)
            return
        if declared is not None and declared > self.max_bytes:
            await envelope_response(413, TOO_BIG_MESSAGE)(scope, receive, send)
            return

        received = 0
        started = False

        async def counted_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise BodyTooBig
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counted_receive, tracked_send)
        except BodyTooBig:
            if not started:
                await envelope_response(413, TOO_BIG_MESSAGE)(scope, receive, send)


def _declared_length(scope: Scope) -> int | None | str:
    """The Content-Length as a number, None when absent, "invalid" when wrong."""
    for name, value in scope.get("headers", []):
        if name == b"content-length":
            text = value.decode("latin-1").strip()
            return int(text) if text.isdigit() else "invalid"
    return None
