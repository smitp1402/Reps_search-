"""Starting the MCP server and what it tells an AI application about itself."""

import asyncio

import pytest
from mcp import Client

from app.mcp_server.__main__ import main
from app.mcp_server.server import build_server


def test_no_tool_takes_a_user_and_the_instructions_say_the_user_is_fixed():
    async def run():
        async with Client(build_server(tools=None)) as client:
            return (await client.list_tools()).tools, client.instructions

    tools, instructions = asyncio.run(run())

    assert tools
    for tool in tools:
        assert not any(
            "user" in name for name in tool.input_schema.get("properties", {})
        )
    assert "demo user" in instructions
    assert "cannot choose" in instructions


@pytest.mark.parametrize("value", [None, "", "   "])
def test_start_without_a_configured_user_stops_with_a_message(
    value, monkeypatch, capsys
):
    if value is None:
        monkeypatch.delenv("REPS_MCP_USER", raising=False)
    else:
        monkeypatch.setenv("REPS_MCP_USER", value)

    with pytest.raises(SystemExit) as stopped:
        main()

    output = capsys.readouterr()
    assert stopped.value.code == 2
    assert "REPS_MCP_USER" in output.err
    assert output.out == ""  # standard output carries only protocol messages
