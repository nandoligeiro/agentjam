# Developer-preview backend image; not a production deployment.
FROM python:3.13-slim AS build
WORKDIR /build
COPY pyproject.toml ./
COPY src ./src
RUN python -m pip wheel --no-cache-dir --wheel-dir /wheels .

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 AGENTJAM_DB=/data/agentjam.db
RUN groupadd --gid 10001 agentjam && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin agentjam \
    && mkdir -p /data && chown 10001:10001 /data
COPY --from=build /wheels /wheels
RUN python -m pip install --no-cache-dir --no-index --find-links=/wheels agentjam && rm -rf /wheels && python -m pip check
WORKDIR /data
USER 10001:10001
# Host networking is required for the documented Linux-only local smoke test.
# Do not expose this single-operator API on a shared network.
CMD ["python","-m","uvicorn","agentjam.main:app","--host","127.0.0.1","--port","8000"]
