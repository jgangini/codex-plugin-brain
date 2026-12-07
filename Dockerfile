FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1 AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
RUN mkdir /data && chown 10001:10001 /data

FROM base AS transport
COPY requirements-transport.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements-transport.txt
COPY brain/ brain/
USER 10001:10001
CMD ["python", "-m", "brain.server"]

FROM base AS runtime
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt
COPY brain/ brain/
USER 10001:10001
CMD ["python", "-m", "brain.server"]
