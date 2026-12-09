FROM python:3.13-slim-bookworm AS encode

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 renderer \
    && useradd --uid 10001 --gid 10001 --no-create-home renderer

COPY scripts/ /opt/make-video/scripts/
ENV HOME=/work TMPDIR=/work PYTHONDONTWRITEBYTECODE=1
WORKDIR /work
USER 10001:10001
CMD ["python", "--version"]

FROM encode AS kokoro
USER root
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: \
      -r /opt/make-video/scripts/requirements.txt \
    && apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && mkdir -p /opt/make-video/models \
    && for asset in kokoro-v1.0.onnx voices-v1.0.bin; do \
      curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' --retry 3 \
        "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/$asset" \
        --output "/opt/make-video/models/$asset"; \
    done \
    && PYTHONPATH=/opt/make-video/scripts python -c "from kokoro_assets import verify_assets; verify_assets('/opt/make-video/models/kokoro-v1.0.onnx', '/opt/make-video/models/voices-v1.0.bin')" \
    && apt-get purge -y --auto-remove curl \
    && rm -rf /var/lib/apt/lists/*
USER 10001:10001
