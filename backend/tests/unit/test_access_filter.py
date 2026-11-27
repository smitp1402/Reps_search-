"""The access filter decides what one user may search. These tests need no database."""

from qdrant_client import models

from app.access.scope import Scope, build_filter


def conditions(search_filter: models.Filter) -> dict[str, object]:
    """Turn the 'must' list of one branch into {field: allowed value(s)}."""
    found: dict[str, object] = {}
    for condition in search_filter.must:
        match = condition.match
        found[condition.key] = (
            set(match.any) if isinstance(match, models.MatchAny) else match.value
        )
    return found


def branches(search_filter: models.Filter) -> dict[str, dict[str, object]]:
    """The filter is 'branch OR branch'. Return each branch by its source label."""
    by_source = {}
    for branch in search_filter.should:
        fields = conditions(branch)
        by_source[fields["source"]] = fields
    return by_source


def test_user_with_one_play_gets_knowledge_and_history_branches() -> None:
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset({"p1"}))

    found = branches(build_filter(scope))

    assert found == {
        "knowledge": {"source": "knowledge", "company_id": "c1", "play_id": {"p1"}},
        "history": {"source": "history", "company_id": "c1", "user_id": "u1"},
    }


def test_user_with_many_plays_lists_all_of_them() -> None:
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset({"p1", "p2"}))

    found = branches(build_filter(scope))

    assert found["knowledge"]["play_id"] == {"p1", "p2"}


def test_user_without_plays_gets_only_the_history_branch() -> None:
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset())

    found = branches(build_filter(scope))

    assert list(found) == ["history"]
    assert found["history"] == {
        "source": "history",
        "company_id": "c1",
        "user_id": "u1",
    }


def test_every_branch_names_the_company() -> None:
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset({"p1"}))

    for fields in branches(build_filter(scope)).values():
        assert fields["company_id"] == "c1"


def test_filter_has_no_open_parts() -> None:
    """Nothing outside the two branches: no top-level 'must' and no 'must_not'."""
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset({"p1"}))

    search_filter = build_filter(scope)

    assert not search_filter.must
    assert not search_filter.must_not
    assert all(not branch.should for branch in search_filter.should)


def test_scope_cannot_be_changed_after_creation() -> None:
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset({"p1"}))

    try:
        scope.user_id = "someone-else"  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("Scope must be frozen")


def test_only_history_removes_the_knowledge_branch() -> None:
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset({"p1"}))

    found = branches(build_filter(scope, only=frozenset({"history"})))

    assert list(found) == ["history"]


def test_only_knowledge_removes_the_history_branch() -> None:
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset({"p1"}))

    found = branches(build_filter(scope, only=frozenset({"knowledge"})))

    assert list(found) == ["knowledge"]
    assert found["knowledge"]["company_id"] == "c1"


def test_only_knowledge_for_a_user_without_plays_matches_nothing() -> None:
    """No branch is left. The filter must then match nothing, not everything."""
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset())

    search_filter = build_filter(scope, only=frozenset({"knowledge"}))

    assert not search_filter.should
    assert conditions(search_filter) == {"source": "__nothing__"}


def test_unknown_source_name_cannot_widen_the_filter() -> None:
    scope = Scope(user_id="u1", company_id="c1", play_ids=frozenset({"p1"}))

    search_filter = build_filter(scope, only=frozenset({"everything"}))

    assert conditions(search_filter) == {"source": "__nothing__"}
