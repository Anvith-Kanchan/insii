FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr ca-certificates && rm -rf /var/lib/apt/lists/*
COPY backend/pyproject.toml backend/README.md ./backend/
COPY backend/app ./backend/app
COPY backend/migrations ./backend/migrations
COPY backend/alembic.ini ./backend/alembic.ini
WORKDIR /app/backend
RUN pip install .
RUN useradd --create-home --uid 10001 insii && mkdir -p storage && chown -R insii:insii /app
USER insii
ENV APP_ENV=production SEED_DEMO=false SESSION_HTTPS_ONLY=true STORAGE_DIR=/app/backend/storage/objects
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
