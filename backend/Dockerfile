# One image for both the API and the loader; docker-compose.yml picks the command.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# Package installer, pinned to the version used in development.
COPY --from=ghcr.io/astral-sh/uv:0.11.3 /uv /usr/local/bin/uv

WORKDIR /app

# Install packages first, so this layer is reused when only code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# The account the app runs as. Made before the code is copied, so this layer is reused.
RUN useradd --create-home --uid 10001 appuser

COPY app ./app
COPY loader ./loader

# Do not run as root. The files stay owned by root: the app only reads them.
# (Changing their owner would copy every installed package into a second layer.)
USER appuser

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
