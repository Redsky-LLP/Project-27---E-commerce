ARG PYTHON_IMAGE=python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
FROM ${PYTHON_IMAGE}

LABEL org.opencontainers.image.title="Fayis E-commerce P00 baseline" \
      org.opencontainers.image.description="Synthetic, local-only Django/PostgreSQL baseline" \
      org.opencontainers.image.source="local-greenfield"

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt \
    && python -m pip check \
    && groupadd --system app \
    && useradd --system --gid app --no-create-home app
COPY --chown=app:app manage.py .
COPY --chown=app:app config config
COPY --chown=app:app preview preview
COPY --chown=app:app accounts accounts
COPY --chown=app:app catalogue catalogue
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=6 \
    CMD ["python", "-c", "from urllib.request import urlopen; r=urlopen('http://127.0.0.1:8000/health/ready/', timeout=2); raise SystemExit(0 if r.status == 200 else 1)"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "30", "--access-logfile", "-", "--error-logfile", "-"]
