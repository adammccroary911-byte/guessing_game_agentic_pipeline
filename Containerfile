# Guessing game image. Local only: build with Podman, never push.
#   podman build --target test -t localhost/guessing-game:test .   # runs pytest
#   podman build -t localhost/guessing-game:local .                # the app
FROM docker.io/library/python:3.12-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ANONYMIZED_TELEMETRY=False
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && useradd --create-home --uid 10001 game

FROM base AS test
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY --chown=game:game game.py store.py app.py pytest.ini ./
COPY --chown=game:game static ./static
COPY --chown=game:game tests ./tests
USER game
ENV CHROMA_PATH=/tmp/chroma
CMD ["python", "-m", "pytest"]

FROM base AS runtime
COPY --chown=game:game game.py store.py app.py ./
COPY --chown=game:game static ./static
USER game
ENV CHROMA_PATH=/home/game/chroma_data
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
