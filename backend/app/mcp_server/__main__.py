"""Start the MCP server over standard input and output:  python -m app.mcp_server

The AI application starts this process and talks to it through those two streams.
So nothing else may be written to standard output: messages go to standard error.
"""

import logging
import os
import sys

from app.api.rate_limit import RateLimiter
from app.engine import build_engine
from app.main import settings_or_exit
from app.mcp_server.server import build_server
from app.mcp_server.tools import RepsTools

USER_VARIABLE = "REPS_MCP_USER"
CONFIG_ERROR_EXIT_CODE = 2


def main() -> None:
    username = os.environ.get(USER_VARIABLE, "").strip()
    if not username:
        sys.stderr.write(
            f"Cannot start: set {USER_VARIABLE} to the username the tools act for.\n"
        )
        raise SystemExit(CONFIG_ERROR_EXIT_CODE)
    settings = settings_or_exit()
    logging.basicConfig(level=settings.log_level, stream=sys.stderr)
    tools = RepsTools(
        build_engine(settings),
        username,
        RateLimiter(settings.rate_limit_per_minute),
    )
    build_server(tools).run("stdio")


if __name__ == "__main__":
    main()
