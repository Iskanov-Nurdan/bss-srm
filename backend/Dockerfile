FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod

# libmagic - определение MIME по содержимому; pango/harfbuzz/шрифт DejaVu - WeasyPrint (PDF-отчёты)
RUN apt-get update && apt-get install -y --no-install-recommends \
        libmagic1 \
        libpango-1.0-0 \
        libpangoft2-1.0-0 \
        libharfbuzz0b \
        libffi8 \
        shared-mime-info \
        fonts-dejavu-core \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ARG INSTALL_DEV=false
COPY requirements.txt requirements-dev.txt ./
RUN if [ "$INSTALL_DEV" = "true" ]; then pip install -r requirements-dev.txt; else pip install -r requirements.txt; fi

COPY . .

RUN useradd --create-home --uid 1000 app && mkdir -p /data /app/staticfiles && chown -R app:app /app /data
USER app

EXPOSE 8000 8001

# Один образ: gunicorn (HTTP), uvicorn (WS), celery worker/beat - команда задаётся в compose.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "-k", "gthread", "--workers", "4", "--threads", "8", "--timeout", "120"]
