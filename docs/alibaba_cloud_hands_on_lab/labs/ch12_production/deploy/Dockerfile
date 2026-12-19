# syntax=docker/dockerfile:1
# signature: written to be correct, not built in this lab (no Docker daemon, no API key).
# Base image pinned to a patch release (tag existed on Docker Hub on 2026-12-19); for a reproducible build pin the digest (@sha256:...) as well.
# Build context is labs/ :   docker build -f ch12_production/deploy/Dockerfile -t qwen-lab-svc:0.1 .

FROM python:3.12.16-slim-bookworm AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
COPY ch12_production/deploy/requirements-service.txt /tmp/requirements-service.txt
RUN /opt/venv/bin/pip install -r /tmp/requirements-service.txt

FROM python:3.12.16-slim-bookworm AS runtime
# compilers, pip and the build cache stay in the first stage; only the finished virtualenv is copied over
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin app && mkdir /data && chown app /data
COPY --from=build /opt/venv /opt/venv
WORKDIR /app
COPY qwenlab ./qwenlab
COPY ch12_production/*.py ./ch12_production/
COPY data/ch12/prices.json ./data/ch12/prices.json
ENV PATH=/opt/venv/bin:$PATH PYTHONPATH=/app:/app/ch12_production PYTHONUNBUFFERED=1 \
    AUDIT_LOG_PATH=/data/audit.jsonl DRAIN_SECONDS=20 DRAIN_DELAY_SECONDS=5
USER app
EXPOSE 8000
# liveness only: /healthz must not call Alibaba Cloud, or an outage there would make the orchestrator kill healthy pods
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).status == 200 else 1)"
# exec form: uvicorn is PID 1 and receives SIGTERM directly. On SIGTERM the app flips /readyz to 503 at once and keeps serving for DRAIN_DELAY_SECONDS;
# only then uvicorn stops listening and waits up to --timeout-graceful-shutdown (>= DRAIN_SECONDS) for in-flight requests.
# The orchestrator's grace period must cover both: DRAIN_DELAY_SECONDS + --timeout-graceful-shutdown + a margin.
CMD ["uvicorn", "17_service:app", "--app-dir", "/app/ch12_production", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "25"]
