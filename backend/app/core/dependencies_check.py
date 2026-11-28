"""Reachability checks for the services the API depends on.

For now this only opens a TCP connection. Real client checks replace it when the
database clients are added.
"""

import asyncio
from collections.abc import Awaitable, Callable
from urllib.parse import urlparse

from app.core.config import Settings
from app.core.schemas import DependencyStatus

CONNECT_TIMEOUT_SECONDS = 2.0
DEFAULT_QDRANT_PORT = 6333

DependencyChecker = Callable[[Settings], Awaitable[DependencyStatus]]


async def can_connect(host: str, port: int) -> bool:
    try:
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=CONNECT_TIMEOUT_SECONDS
        )
    except (OSError, TimeoutError):
        return False
    writer.close()
    await writer.wait_closed()
    return True


async def check_dependencies(settings: Settings) -> DependencyStatus:
    """Checks at the same time whether PostgreSQL and Qdrant accept a connection."""
    qdrant = urlparse(settings.qdrant_url)
    postgres_up, qdrant_up = await asyncio.gather(
        can_connect(settings.postgres_host, settings.postgres_port),
        can_connect(qdrant.hostname or "127.0.0.1", qdrant.port or DEFAULT_QDRANT_PORT),
    )
    return DependencyStatus(
        postgres="up" if postgres_up else "down",
        qdrant="up" if qdrant_up else "down",
    )
