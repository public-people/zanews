# syntax=docker/dockerfile:1

FROM python:3.14-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /uvx /bin/

# Install locked production dependencies before copying the application for
# better layer caching. Test-only dependencies remain in the dev group.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev

COPY . .

# Settings requires these values at import time. collectstatic does not connect
# to the database, so the placeholder URL is never used for a connection.
RUN DJANGO_SECRET_KEY=build-only \
    DATABASE_URL=postgres://build:build@localhost/build \
    TAG_MANAGER_ENABLED=false \
    python manage.py collectstatic --noinput


FROM python:3.14-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

# Production defaults to an unprivileged user. Compose can still override these
# to match the host user's UID/GID for bind-mounted development work.
ARG USER_ID=1001
ARG GROUP_ID=1001
RUN groupadd --gid "$GROUP_ID" django \
    && useradd --system --uid "$USER_ID" --gid django --home-dir /app django

WORKDIR /app
COPY --from=builder --chown=django:django /opt/venv /opt/venv
COPY --from=builder --chown=django:django /app /app

USER django
EXPOSE 5000

# Static files were collected in the builder; startup only runs the application.
CMD ["gunicorn", \
     "--worker-class", "gevent", \
     "--bind", "0.0.0.0:5000", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "zanews.wsgi:application"]
