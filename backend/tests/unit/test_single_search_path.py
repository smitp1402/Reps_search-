"""Only app/pipeline/retriever.py may read pieces from the vector store.

This test reads the source code. It fails if any other application or loader file
calls a Qdrant method that returns stored pieces, so a second search path without
the access filter cannot be added by accident.
"""

import ast
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
CHECKED_FOLDERS = ("app", "loader")
ALLOWED_FILE = BACKEND / "app" / "pipeline" / "retriever.py"

# Qdrant client methods that return stored pieces.
READ_METHODS = frozenset(
    {
        "query_points",
        "query_batch_points",
        "query_points_groups",
        "search",
        "search_batch",
        "search_groups",
        "scroll",
        "retrieve",
        "recommend",
        "recommend_batch",
        "recommend_groups",
        "discover",
        "discover_batch",
    }
)


def uses_qdrant(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            continue
        if any(name.split(".")[0] == "qdrant_client" for name in names):
            return True
    return False


def read_calls(path: Path) -> list[str]:
    """Calls that read pieces, in files that use the Qdrant library at all.

    Files without that import are skipped: `.search()` there is a text pattern search.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    if not uses_qdrant(tree):
        return []
    return [
        f"{path.relative_to(BACKEND)}:{node.lineno} .{node.func.attr}()"
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in READ_METHODS
    ]


def test_only_the_retriever_reads_pieces() -> None:
    found = [
        call
        for folder in CHECKED_FOLDERS
        for path in sorted((BACKEND / folder).rglob("*.py"))
        if path != ALLOWED_FILE
        for call in read_calls(path)
    ]

    assert found == [], "search outside app/pipeline/retriever.py: " + "; ".join(found)


def test_the_check_finds_the_calls_in_the_retriever() -> None:
    """Proof that the scan works: the retriever itself must show up."""
    calls = read_calls(ALLOWED_FILE)

    assert any("query_points" in call for call in calls)
    assert any("scroll" in call for call in calls)
