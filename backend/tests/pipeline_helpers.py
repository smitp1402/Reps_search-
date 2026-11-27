"""Stand-ins for the AI parts, and an Engine wired to the private test data."""

from collections.abc import Iterator, Sequence

from app.core.config import Settings, load_settings
from app.db.connection import connect
from app.pipeline.classifier import ClassifierResult
from app.pipeline.orchestrator import Engine
from loader.embed import FakeEmbedder
from tests.conftest import DIMENSIONS, World


def classified(
    category: str = "company", needs: Sequence[str] = ("knowledge",), **extra
):
    values = {
        "category": category,
        "needs": list(needs) if category == "company" else [],
        "has_off_topic_part": False,
        "about_other_person": False,
        "names": [],
        "search_query": "",
    }
    return ClassifierResult(**{**values, **extra})


class ScriptedClassifier:
    """Always gives the prepared label. The search text is the question itself."""

    def __init__(self, result: ClassifierResult) -> None:
        self.result = result
        self.calls: list[tuple[str, tuple[str, ...], str]] = []

    def classify(self, question, known_terms, user_name=""):
        self.calls.append((question, tuple(known_terms), user_name))
        return self.result.model_copy(
            update={"search_query": self.result.search_query or question}
        )


class ScriptedWriter:
    """Gives the prepared answer in small chunks and remembers what it was asked."""

    def __init__(self, answer: str = "The rate is 94.2% [1].") -> None:
        self.answer = answer
        self.calls: list[tuple[str, str]] = []

    def stream(self, instructions: str, user_text: str) -> Iterator[str]:
        self.calls.append((instructions, user_text))
        for start in range(0, len(self.answer), 4):
            yield self.answer[start : start + 4]


class CountingEmbedder(FakeEmbedder):
    def __init__(self) -> None:
        super().__init__(DIMENSIONS)
        self.calls = 0

    def embed(self, texts):
        self.calls += 1
        return super().embed(texts)


def settings_for_tests(**overrides) -> Settings:
    """Fake AI mode, real database addresses from the environment."""
    real = load_settings()
    values = {
        "ai_mode": "fake",
        "postgres_host": real.postgres_host,
        "postgres_port": real.postgres_port,
        "postgres_user": real.postgres_user,
        "postgres_password": real.postgres_password,
        "postgres_db": real.postgres_db,
        "qdrant_url": real.qdrant_url,
        "data_dir": real.data_dir,
        "grounding_threshold": 0.05,
    }
    return Settings(_env_file=None, **{**values, **overrides})


def make_engine(
    world: World,
    classifier,
    writer=None,
    embedder=None,
    **setting_overrides,
) -> Engine:
    settings = settings_for_tests(
        qdrant_collection=world.collection, **setting_overrides
    )

    def open_connection(user_id=None):
        connection = connect(settings)
        connection.execute(f'SET search_path TO "{world.collection}"')
        connection.commit()
        return connection

    return Engine(
        settings=settings,
        connect=open_connection,
        qdrant=world.client,
        embedder=embedder or CountingEmbedder(),
        classifier=classifier,
        writer=writer or ScriptedWriter(),
    )
