# syntax=docker/dockerfile:1.19@sha256:b6afd42430b15f2d2a4c5a02b919e98a525b785b1aaff16747d2f623364e39b6
ARG UV_IMAGE=ghcr.io/astral-sh/uv:python3.12-bookworm-slim@sha256:e5b65587bce7de595f299855d7385fe7fca39b8a74baa261ba1b7147afa78e58

FROM ${UV_IMAGE} AS builder

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /src

COPY pyproject.toml uv.lock .python-version ./
COPY packages/common/pyproject.toml packages/common/
COPY apps/auth/pyproject.toml apps/auth/
COPY apps/booking/pyproject.toml apps/booking/
COPY apps/catalog/pyproject.toml apps/catalog/
COPY apps/notification/pyproject.toml apps/notification/

COPY packages/common/src packages/common/src
COPY apps/notification/src apps/notification/src
COPY apps/notification/migrations apps/notification/migrations
COPY apps/notification/alembic.ini apps/notification/alembic.ini

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --package notification-service

FROM ${UV_IMAGE} AS runtime

LABEL org.opencontainers.image.title="NeZanyato notification service" \
      org.opencontainers.image.source="https://github.com/dadjil/NeZanyato-Course"

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ALEMBIC_CONFIG=/src/apps/notification/alembic.ini \
    SERVICE_MODULE=notification_service.main \
    SERVICE_PORT=8004

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin app

COPY --from=builder --chown=10001:10001 /opt/venv /opt/venv
COPY --chown=10001:10001 --from=builder /src /src
COPY --chown=10001:10001 infra/docker/python-entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0555 /usr/local/bin/entrypoint.sh

USER 10001:10001
WORKDIR /src
EXPOSE 8004

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
