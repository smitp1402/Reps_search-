from app.pipeline.recommend import (
    IN_YOUR_PLAYS,
    NOT_PRACTISED,
    RELATED,
    SAME_PLAY,
    RepOption,
    recommend,
)

THRESHOLD = 0.35


def rep(rep_id: str, rep_type: str = "watch", play: str = "p1", done=False):
    return RepOption(
        rep_id=rep_id,
        title=f"Title {rep_id}",
        rep_type=rep_type,
        task=f"Task {rep_id}",
        play_id=play,
        play_title=f"Play {play}",
        asset_id=None,
        has_file=False,
        has_thumbnail=False,
        done=done,
    )


def chosen(reps, scores=None, cited=(), **extra):
    found = recommend(reps, scores or {}, frozenset(cited), THRESHOLD, **extra)
    return [(item.rep.rep_id, item.reason) for item in found]


def test_a_cited_rep_is_not_recommended():
    result = chosen([rep("w1"), rep("p", "practice")], cited={"w1"})

    assert [rep_id for rep_id, _ in result] == ["p"]


def test_reps_that_match_the_question_come_first_best_score_first():
    reps = [rep("low"), rep("p", "practice"), rep("high")]

    result = chosen(reps, scores={"low": 0.40, "high": 0.80})

    assert result[:2] == [("high", RELATED), ("low", RELATED)]


def test_a_score_below_the_limit_does_not_count_as_related():
    result = chosen([rep("w1", play="p2")], scores={"w1": 0.34})

    assert result == [("w1", IN_YOUR_PLAYS)]


def test_unpractised_practice_rep_of_a_cited_play_comes_before_other_reps():
    reps = [
        rep("cited", play="p1"),
        rep("other-play", "practice", play="p2"),
        rep("same-play", "practice", play="p1"),
    ]

    result = chosen(reps, cited={"cited"})

    assert result == [("same-play", SAME_PLAY), ("other-play", NOT_PRACTISED)]


def test_other_reps_are_ordered_unpractised_then_watch_then_practised():
    reps = [
        rep("practised", "practice", done=True),
        rep("watch"),
        rep("open", "practice"),
    ]

    result = chosen(reps)

    assert result == [
        ("open", NOT_PRACTISED),
        ("watch", IN_YOUR_PLAYS),
        ("practised", IN_YOUR_PLAYS),
    ]


def test_a_practised_rep_of_a_cited_play_is_labelled_same_play():
    reps = [rep("cited"), rep("practised", "practice", done=True)]

    assert chosen(reps, cited={"cited"}) == [("practised", SAME_PLAY)]


def test_at_most_three_reps_are_recommended():
    reps = [rep(f"w{number}") for number in range(6)]

    assert len(chosen(reps)) == 3
    assert len(chosen(reps, limit=2)) == 2


def test_nothing_is_recommended_when_every_rep_is_cited_or_there_is_none():
    assert chosen([]) == []
    assert chosen([rep("w1")], cited={"w1"}) == []


def test_the_input_is_not_changed():
    reps = [rep("b"), rep("a")]

    chosen(reps, scores={"a": 0.9})

    assert [item.rep_id for item in reps] == ["b", "a"]
