"""The tools an AI application may call, with the descriptions it reads.

No tool takes a user: an AI model must never be able to choose whose data it reads.
Only refusals with a safe message reach the caller; any other failure shows no detail.
"""

from collections.abc import Callable

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from app.core.errors import AccessError, InvalidQueryError, TooManyRequestsError
from app.mcp_server.contract import AnswerResult, ScoreResult, SearchResult
from app.mcp_server.tools import AnswerFailed, RepsTools

SERVER_NAME = "reps-search"
INSTRUCTIONS = (
    "Search the assigned training materials, the practice history and the scores of "
    "one sales representative. The representative is a demo user fixed in this "
    "server's settings; you cannot choose another one. Answer from what the tools "
    "return and cite it. For a checked answer, use ask_reps and repeat its answer "
    "as it is, also when it refuses."
)
REFUSALS = (AccessError, AnswerFailed, InvalidQueryError, TooManyRequestsError)


def _safely[Result](action: Callable[[], Result]) -> Result:
    try:
        return action()
    except REFUSALS as refusal:
        raise ToolError(str(refusal)) from refusal


def build_server(tools: RepsTools) -> MCPServer:
    """One server for the one user the tools were built for."""
    server = MCPServer(SERVER_NAME, instructions=INSTRUCTIONS)

    @server.tool()
    def search_plays(query: str) -> SearchResult:
        """Search the training content of the user's assigned Plays: product facts,
        tables, documents and videos. Returns passages with citations, not an answer.
        """
        return _safely(lambda: tools.search_plays(query))

    @server.tool()
    def search_feedback(query: str) -> SearchResult:
        """Search the user's own practice submissions and the coach feedback on them:
        what the user said and what the coach wrote. Returns passages with citations.
        """
        return _safely(lambda: tools.search_feedback(query))

    @server.tool()
    def get_scores() -> ScoreResult:
        """The user's own practice scores (out of 10) and their average."""
        return _safely(tools.get_scores)

    @server.tool()
    def ask_reps(question: str) -> AnswerResult:
        """Get a finished answer to the user's question, checked by the Reps app:
        grounded in the user's materials and scores with citations, or a fixed
        refusal. Pass the question in the user's own words. Prefer this tool when
        the user wants an answer rather than passages.
        """
        return _safely(lambda: tools.ask_reps(question))

    return server
