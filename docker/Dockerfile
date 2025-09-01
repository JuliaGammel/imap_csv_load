# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

ENV POETRY_VERSION=1.8.2 \
    POETRY_VIRTUALENVS_CREATE=false \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && \
    apt-get install --no-install-recommends -y build-essential && \
    pip install --no-cache-dir "poetry==$POETRY_VERSION" && \
    apt-get purge -y build-essential && \
    apt-get autoremove -y && \
    rm -rf /var/lib/apt/lists/*

RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app

COPY pyproject.toml /app/

RUN poetry lock --no-interaction --no-ansi \
 && poetry install --no-root --only main --no-interaction --no-ansi

COPY . /app

EXPOSE 8000

# Чтобы сразу сделать миграцию
CMD /bin/sh -c "\
until pg_isready -h db -U \"$POSTGRES_USER\"; do sleep 1; done && \
poetry run alembic upgrade head || true && \
exec poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000 \
"