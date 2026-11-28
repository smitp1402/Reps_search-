"""The rules a question text must meet, shared by every way into the search."""

from app.core.errors import InvalidQueryError


def clean_query(raw_query: str, max_chars: int) -> str:
    """Trim the query and enforce the length rules. Returns the cleaned text."""
    query = raw_query.strip()
    if not query:
        raise InvalidQueryError("The query is empty. Type a question.")
    if len(query) > max_chars:
        raise InvalidQueryError(
            f"The query is too long. The limit is {max_chars} characters."
        )
    return query
