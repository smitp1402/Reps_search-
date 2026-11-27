"""Reject rows that are readable but wrong in meaning, each with a reason.

Tables are checked in dependency order (companies first, feedback last), and every
check uses only rows that were kept before it. So rejecting a submission also rejects
its feedback.

The rule that protects against data leaks: a user keeps an assignment only when the
Play exists and belongs to the user's own company.
"""

from collections.abc import Callable, Iterable

from loader.models import (
    Asset,
    Assignment,
    Feedback,
    ParsedTables,
    Play,
    Rejected,
    Rep,
    Submission,
    User,
)

type Check[T] = Callable[[T], str | None]
type Kept[T] = tuple[tuple[T, ...], tuple[Rejected, ...]]


def keep_valid[T](table: str, records: Iterable[T], check: Check[T]) -> Kept[T]:
    """Split records into kept ones and rejected ones. `check` returns a reason or None."""
    kept: list[T] = []
    rejected: list[Rejected] = []
    for record in records:
        reason = check(record)
        if reason is None:
            kept.append(record)
        else:
            rejected.append(Rejected(table=table, row_id=record.id, reason=reason))  # type: ignore[attr-defined]
    return tuple(kept), tuple(rejected)


def first_of_each_id[T](table: str, records: Iterable[T]) -> Kept[T]:
    """Keep the first row for each id; later rows with the same id are rejected."""
    seen: set[str] = set()

    def check(record: T) -> str | None:
        record_id: str = record.id  # type: ignore[attr-defined]
        if record_id in seen:
            return f"duplicate id '{record_id}'"
        seen.add(record_id)
        return None

    return keep_valid(table, records, check)


def with_unique_ids[T](table: str, records: Iterable[T], check: Check[T]) -> Kept[T]:
    """Apply the duplicate-id rule, then the table's own rule."""
    unique, duplicate = first_of_each_id(table, records)
    kept, rejected = keep_valid(table, unique, check)
    return kept, (*duplicate, *rejected)


def check_users(users: Iterable[User], company_ids: frozenset[str]) -> Kept[User]:
    owner_of_username: dict[str, str] = {}

    def check(user: User) -> str | None:
        if user.company_id not in company_ids:
            return f"company '{user.company_id}' does not exist"
        if user.username in owner_of_username:
            return f"username '{user.username}' is already used by user '{owner_of_username[user.username]}'"
        owner_of_username[user.username] = user.id
        return None

    return with_unique_ids("users", users, check)


def check_company_exists[T](
    table: str, records: Iterable[T], company_ids: frozenset[str]
) -> Kept[T]:
    def check(record: T) -> str | None:
        company_id: str = record.company_id  # type: ignore[attr-defined]
        return (
            None
            if company_id in company_ids
            else f"company '{company_id}' does not exist"
        )

    return with_unique_ids(table, records, check)


def check_reps(
    reps: Iterable[Rep], plays: dict[str, Play], assets: dict[str, Asset]
) -> Kept[Rep]:
    def check(rep: Rep) -> str | None:
        play = plays.get(rep.play_id)
        if play is None:
            return f"Play '{rep.play_id}' does not exist"
        if play.company_id != rep.company_id:
            return f"Play '{play.id}' belongs to another company ('{play.company_id}')"
        if rep.asset_id is None:
            return "watch Rep has no asset" if rep.rep_type == "watch" else None
        asset = assets.get(rep.asset_id)
        if asset is None:
            return f"asset '{rep.asset_id}' does not exist"
        if asset.company_id != rep.company_id:
            return (
                f"asset '{asset.id}' belongs to another company ('{asset.company_id}')"
            )
        return None

    return with_unique_ids("rep", reps, check)


def check_assignments(
    assignments: Iterable[Assignment], users: dict[str, User], plays: dict[str, Play]
) -> Kept[Assignment]:
    seen_pairs: set[tuple[str, str]] = set()

    def check(assignment: Assignment) -> str | None:
        user = users.get(assignment.user_id)
        if user is None:
            return f"user '{assignment.user_id}' does not exist"
        play = plays.get(assignment.play_id)
        if play is None:
            return f"Play '{assignment.play_id}' does not exist"
        if play.company_id != user.company_id:
            return (
                f"user '{user.username}' is in company '{user.company_id}' but Play '{play.id}' "
                f"belongs to another company ('{play.company_id}')"
            )
        pair = (user.id, play.id)
        if pair in seen_pairs:
            return f"Play '{play.id}' is already assigned to user '{user.username}'"
        seen_pairs.add(pair)
        return None

    return with_unique_ids("play_assignment", assignments, check)


def submission_link_problem(
    submission: Submission, user: User, rep: Rep | None, asset: Asset | None
) -> str | None:
    """Check that the submission, its user, its Rep and its asset belong together."""
    if submission.company_id != user.company_id:
        return (
            f"user '{user.username}' belongs to another company ('{user.company_id}')"
        )
    if rep is None:
        return f"Rep '{submission.rep_id}' does not exist"
    if rep.rep_type != "practice":
        return f"Rep '{rep.id}' is not a practice Rep"
    if rep.company_id != user.company_id:
        return f"Rep '{rep.id}' belongs to another company ('{rep.company_id}')"
    if asset is None:
        return f"asset '{submission.asset_id}' does not exist"
    if asset.company_id != user.company_id:
        return f"asset '{asset.id}' belongs to another company ('{asset.company_id}')"
    return None


def check_submissions(
    submissions: Iterable[Submission],
    users: dict[str, User],
    reps: dict[str, Rep],
    assets: dict[str, Asset],
) -> Kept[Submission]:
    content_asset_ids = frozenset(rep.asset_id for rep in reps.values() if rep.asset_id)
    owner_of_asset: dict[str, str] = {}

    def check(submission: Submission) -> str | None:
        user = users.get(submission.user_id)
        if user is None:
            return f"user '{submission.user_id}' does not exist"
        problem = submission_link_problem(
            submission,
            user,
            reps.get(submission.rep_id),
            assets.get(submission.asset_id),
        )
        if problem is not None:
            return problem
        if submission.asset_id in content_asset_ids:
            return f"asset '{submission.asset_id}' is training content of a watch Rep"
        if submission.asset_id in owner_of_asset:
            return (
                f"asset '{submission.asset_id}' is already used by submission "
                f"'{owner_of_asset[submission.asset_id]}'"
            )
        owner_of_asset[submission.asset_id] = submission.id
        return None

    return with_unique_ids("submission", submissions, check)


def check_feedback(
    feedback: Iterable[Feedback], submissions: dict[str, Submission]
) -> Kept[Feedback]:
    def check(item: Feedback) -> str | None:
        submission = submissions.get(item.submission_id)
        if submission is None:
            return f"submission '{item.submission_id}' was rejected or does not exist"
        if submission.company_id != item.company_id:
            return f"submission '{submission.id}' belongs to another company ('{submission.company_id}')"
        return None

    return with_unique_ids("feedback", feedback, check)


def by_id[T](records: Iterable[T]) -> dict[str, T]:
    return {record.id: record for record in records}  # type: ignore[attr-defined]


def validate_tables(parsed: ParsedTables) -> ParsedTables:
    """Return new tables that hold only consistent rows, with all rejected rows listed."""
    companies, bad_companies = first_of_each_id("company", parsed.companies)
    company_ids = frozenset(company.id for company in companies)

    users, bad_users = check_users(parsed.users, company_ids)
    plays, bad_plays = check_company_exists("play", parsed.plays, company_ids)
    assets, bad_assets = check_company_exists("asset", parsed.assets, company_ids)

    users_by_id, plays_by_id, assets_by_id = by_id(users), by_id(plays), by_id(assets)

    reps, bad_reps = check_reps(parsed.reps, plays_by_id, assets_by_id)
    assignments, bad_assignments = check_assignments(
        parsed.assignments, users_by_id, plays_by_id
    )
    submissions, bad_submissions = check_submissions(
        parsed.submissions, users_by_id, by_id(reps), assets_by_id
    )
    feedback, bad_feedback = check_feedback(parsed.feedback, by_id(submissions))

    return ParsedTables(
        companies=companies,
        users=users,
        plays=plays,
        assets=assets,
        reps=reps,
        assignments=assignments,
        submissions=submissions,
        feedback=feedback,
        rejected=(
            *parsed.rejected,
            *bad_companies,
            *bad_users,
            *bad_plays,
            *bad_assets,
            *bad_reps,
            *bad_assignments,
            *bad_submissions,
            *bad_feedback,
        ),
    )
