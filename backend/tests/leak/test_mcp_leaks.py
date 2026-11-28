"""Leak test for the MCP tools: no user may ever get another's passage or score.

Uses the same independent rule as the search leak tests, on every active user.
"""

from app.api.rate_limit import RateLimiter
from app.llm.prompts import answer_v1
from app.mcp_server.tools import RepsTools
from tests.conftest import World
from tests.leak.test_leaks import ACTIVE_USERS, Rules
from tests.pipeline_helpers import ScriptedClassifier, classified, make_engine

QUERY = "eradication cooling energy pitch feedback efficiency dose"
MOST_RESULTS = 20


def allowed_texts(world: World, rules: Rules, user: str, source: str) -> list[str]:
    """The cleaned text of every full passage of one kind this user may see."""
    return [
        answer_v1._safe(piece.payload["text"]).strip()
        for piece in world.pieces
        if not piece.payload.get("parent_id")
        and piece.payload["source"] == source
        and rules.may_see(user, piece.payload)
    ]


def belongs_to(passage: str, texts: list[str]) -> bool:
    return any(passage == text or passage.startswith(f"{text}\n") for text in texts)


def tools_for(world: World, username: str) -> RepsTools:
    engine = make_engine(
        world,
        ScriptedClassifier(classified()),
        grounding_threshold=0.0,
        top_sources=MOST_RESULTS,
    )
    return RepsTools(engine, username, RateLimiter(10_000))


def test_no_user_gets_a_passage_outside_their_access(world: World):
    rules = Rules(world.db)
    checked = 0
    for user in rules.active_users:
        tools = tools_for(world, rules.username[user])
        for source, tool in (
            ("knowledge", tools.search_plays),
            ("history", tools.search_feedback),
        ):
            allowed = allowed_texts(world, rules, user, source)
            for passage in tool(QUERY).results:
                assert belongs_to(passage.text, allowed), (
                    rules.username[user],
                    passage.citation,
                )
                checked += 1

    assert len(rules.active_users) == ACTIVE_USERS
    assert checked > ACTIVE_USERS / 2  # the test did look at real passages


def test_no_user_gets_another_users_score(world: World):
    rules = Rules(world.db)
    own: dict[str, list[int]] = {}
    for user, score in world.db.execute(
        "SELECT s.user_id, f.score FROM feedback f"
        " JOIN submission s ON s.id = f.submission_id"
    ):
        own.setdefault(user, []).append(score)

    for user in rules.active_users:
        result = tools_for(world, rules.username[user]).get_scores()

        assert sorted(row.score for row in result.scores) == sorted(own.get(user, []))


def test_the_check_itself_rejects_another_companys_passage(world: World):
    """A test that cannot fail proves nothing."""
    rules = Rules(world.db)
    aaron = rules.user_id["aaron-veldra"]
    foreign = next(
        piece.payload
        for piece in world.pieces
        if not piece.payload.get("parent_id")
        and piece.payload["company_id"] != rules.company_of_user[aaron]
    )

    allowed = allowed_texts(world, rules, aaron, foreign["source"])

    assert not belongs_to(answer_v1._safe(foreign["text"]).strip(), allowed)
