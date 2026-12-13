FROM node:22-bookworm-slim AS renderer
WORKDIR /renderer
COPY backend/renderer/package*.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY backend/renderer/render-presentation.mjs ./

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 app
COPY --from=renderer /usr/local/bin/node /usr/local/bin/node
WORKDIR /app/backend
COPY backend/requirements.lock.txt ./
RUN sed '/^pytest==/d; /^iniconfig==/d; /^pluggy==/d; /^Pygments==/Id' requirements.lock.txt > /tmp/runtime-requirements.txt \
    && pip install -r /tmp/runtime-requirements.txt \
    && rm /tmp/runtime-requirements.txt
COPY --chown=app:app backend/app ./app
COPY --chown=app:app backend/alembic ./alembic
COPY --chown=app:app backend/alembic.ini ./
COPY --from=renderer --chown=app:app /renderer ./renderer
RUN mkdir -p storage && chown app:app storage
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=30s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]


FROM runtime AS test
USER root
RUN pip install -r requirements.lock.txt
COPY --chown=app:app backend/tests ./tests
COPY --chown=app:app backend/pytest.ini ./
USER app

FROM runtime AS production
