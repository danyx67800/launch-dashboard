# syntax=docker/dockerfile:1
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS librerie
COPY requirements.txt /
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir --require-hashes --only-binary :all: -r /requirements.txt \
 && rm -rf /opt/venv/lib/python3.12/site-packages/pip* /opt/venv/bin/pip*

FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
LABEL org.opencontainers.image.title="Launch Dashboard" \
      org.opencontainers.image.description="Telemetria e video dei lanci SpaceX su uno o piu' schermi. Progetto non ufficiale."
COPY --from=librerie /opt/venv /opt/venv
COPY app /app/app
RUN /opt/venv/bin/python -m compileall -q /app && mkdir /dati && chown 1000:1000 /dati
WORKDIR /app
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp DATI=/dati
USER 1000:1000
VOLUME /dati
EXPOSE 8138
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-S", "-c", "import socket; s = socket.create_connection(('127.0.0.1', 8138), 4); s.settimeout(4); s.sendall(b'GET /salute HTTP/1.0\\r\\n\\r\\n'); assert b' 200 ' in s.recv(64)"]
CMD ["uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8138", "--no-access-log", "--timeout-graceful-shutdown", "3"]
