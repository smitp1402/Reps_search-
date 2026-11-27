"""Reachability checks use real local sockets, so no external service is needed."""

import asyncio
import socket

from app.core.config import Settings
from app.core.dependencies_check import can_connect, check_dependencies


def free_port() -> int:
    """Ask the OS for a port that nothing is listening on."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


async def with_listening_server(action):
    server = await asyncio.start_server(lambda _r, w: w.close(), "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        return await action(port)
    finally:
        server.close()
        await server.wait_closed()


def test_can_connect_is_true_when_something_listens():
    async def action(port: int) -> bool:
        return await can_connect("127.0.0.1", port)

    assert asyncio.run(with_listening_server(action)) is True


def test_can_connect_is_false_when_nothing_listens():
    assert asyncio.run(can_connect("127.0.0.1", free_port())) is False


def test_check_dependencies_reports_each_service_separately():
    async def action(open_port: int):
        settings = Settings(
            _env_file=None,
            ai_mode="fake",
            postgres_host="127.0.0.1",
            postgres_port=open_port,
            qdrant_url=f"http://127.0.0.1:{free_port()}",
        )
        return await check_dependencies(settings)

    status = asyncio.run(with_listening_server(action))

    assert status.postgres == "up"
    assert status.qdrant == "down"
