FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    TEMP_JOBS_DIR=/tmp/conversor_jobs \
    JOB_TTL_MINUTES=60

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app.py schemas.py ./
COPY layouts ./layouts
COPY routes ./routes
COPY services ./services

RUN useradd --create-home --shell /usr/sbin/nologin appuser \
    && mkdir -p /tmp/conversor_jobs \
    && chown -R appuser:appuser /app /tmp/conversor_jobs

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD /app/.venv/bin/python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

CMD ["/app/.venv/bin/uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
