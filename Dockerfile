FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY packages ./packages
COPY apps ./apps
COPY config ./config
COPY alembic.ini ./
COPY alembic ./alembic

RUN pip install --no-cache-dir -e ".[dev]"

ENV PYTHONPATH=/app/packages:/app/apps

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
