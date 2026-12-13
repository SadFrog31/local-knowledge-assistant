FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.29 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY src/ src/
RUN uv sync --locked --no-dev --no-editable --no-python-downloads

FROM python:3.12-slim
WORKDIR /app
COPY --from=build /app/.venv .venv
COPY eval/lexical/corpus/ /corpus/
ENV PATH="/app/.venv/bin:$PATH" LKA_DB="/tmp/search.sqlite" PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
CMD ["sh", "-ec", "umask 077; lka --db \"$LKA_DB\" index /corpus && exec uvicorn local_knowledge_assistant.api:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers"]
