"""Which Reps to suggest after an answer. Rules in code: no AI call, no database.

The caller passes only Reps of the user's assigned Plays, so nothing outside the
user's access can be chosen here.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

MAX_RECOMMENDATIONS = 3

# The reasons shown on a card.
RELATED = "Related to your question"
SAME_PLAY = "Same Play as this answer"
NOT_PRACTISED = "Not practised yet"
IN_YOUR_PLAYS = "In your assigned Plays"

PRACTICE = "practice"


@dataclass(frozen=True, slots=True)
class RepOption:
    """A Rep the user may open or practise."""

    rep_id: str
    title: str
    rep_type: str  # "watch" or "practice"
    task: str
    play_id: str
    play_title: str
    asset_id: str | None
    has_file: bool
    has_thumbnail: bool
    done: bool  # the user already has a submission for it


@dataclass(frozen=True, slots=True)
class Recommendation:
    rep: RepOption
    reason: str


def _open_practice(rep: RepOption) -> bool:
    return rep.rep_type == PRACTICE and not rep.done


def _other_order(rep: RepOption) -> int:
    """Unpractised practice Reps, then watch Reps, then practised ones."""
    if _open_practice(rep):
        return 0
    return 2 if rep.done else 1


def recommend(
    reps: Sequence[RepOption],
    scores: Mapping[str, float],
    cited: frozenset[str],
    threshold: float,
    limit: int = MAX_RECOMMENDATIONS,
) -> list[Recommendation]:
    """The best Reps to look at next, best first.

    1. Reps the answer already cites are left out.
    2. Reps whose content matched the question (score at the limit or higher).
    3. Unpractised practice Reps of a Play the answer cites.
    4. Everything else.

    `scores` holds the best search score per Rep ID, `cited` the cited Rep IDs.
    """
    cited_plays = {rep.play_id for rep in reps if rep.rep_id in cited}
    left = [rep for rep in reps if rep.rep_id not in cited]

    def score(rep: RepOption) -> float:
        return scores.get(rep.rep_id, 0.0)

    def rank(rep: RepOption) -> tuple[int, float, int]:
        if score(rep) >= threshold:
            return (0, -score(rep), 0)
        if rep.play_id in cited_plays and _open_practice(rep):
            return (1, 0.0, 0)
        return (2, 0.0, _other_order(rep))

    def reason(rep: RepOption) -> str:
        if score(rep) >= threshold:
            return RELATED
        if rep.play_id in cited_plays:
            return SAME_PLAY
        return NOT_PRACTISED if _open_practice(rep) else IN_YOUR_PLAYS

    # `sorted` is stable, so Reps with the same rank keep the order they came in.
    return [Recommendation(rep, reason(rep)) for rep in sorted(left, key=rank)[:limit]]
