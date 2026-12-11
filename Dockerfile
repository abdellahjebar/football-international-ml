# One image for the whole project (ADR 0002). Targets:
#   app: runtime dependencies only;
#   dev: adds the test and lint tools, used by JupyterLab, the tests and the CI.
FROM python:3.12.16-slim-trixie AS app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLBACKEND=Agg

WORKDIR /app

COPY requirements.txt ./
RUN pip install --require-hashes -r requirements.txt

COPY . .
# The package installs in editable mode, so a mounted source folder is picked up without a rebuild.
# var/ receives the SQLite database in the Compose services: a named volume mounted there keeps its owner.
RUN pip install --no-deps --no-build-isolation --editable . \
 && useradd --system --create-home --uid 10001 app \
 && mkdir -p /app/var \
 && chown -R app /app

USER app

# API (uvicorn) and dashboard (Streamlit), started by docker-compose.yml.
EXPOSE 8000 8501


FROM app AS dev

USER root
COPY requirements-dev.txt ./
RUN pip install --require-hashes -r requirements-dev.txt
USER app
