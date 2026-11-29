"""Build the real parts of the answer pipeline from the settings."""

from qdrant_client import QdrantClient

from app.core.config import Settings
from app.db.connection import connect_app
from app.llm.clients import make_classifier, make_writer
from app.llm.transcriber import make_transcriber
from app.pipeline.orchestrator import Engine
from loader.embed import make_embedder

QDRANT_TIMEOUT_SECONDS = 10


def build_engine(settings: Settings) -> Engine:
    """Nothing here opens a connection yet; that happens on the first use."""
    return Engine(
        settings=settings,
        connect=lambda user_id=None: connect_app(settings, user_id),
        qdrant=QdrantClient(url=settings.qdrant_url, timeout=QDRANT_TIMEOUT_SECONDS),
        embedder=make_embedder(settings),
        classifier=make_classifier(settings),
        writer=make_writer(settings),
        transcriber=make_transcriber(settings),
    )
