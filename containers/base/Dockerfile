FROM --platform=linux/amd64 docker.io/library/python:3.11-slim-bookworm@sha256:0f6686ddd2ccdb042d2b5b15f1cc6f015b2fdf5dc159fcccd9d4ad9d70904898 AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONNOUSERSITE=1

FROM base AS install
ENV PIP_CONFIG_FILE=/dev/null \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1
ARG AGENTICCRE_WHEEL_SHA256

COPY requirements-linux-amd64-py311.txt /tmp/
RUN python -m venv /opt/agenticcre \
    && /opt/agenticcre/bin/python -m pip --isolated install \
        --no-index --require-hashes --only-binary=:all: --no-compile \
        -r /tmp/requirements-linux-amd64-py311.txt

COPY agenticcre-*-py3-none-any.whl /tmp/wheel/
RUN set -eu; \
    set -- /tmp/wheel/agenticcre-*-py3-none-any.whl; \
    test "$#" -eq 1; \
    printf '%s  %s\n' "${AGENTICCRE_WHEEL_SHA256:?pass the reviewed wheel SHA-256}" "$1" | sha256sum -c -; \
    /opt/agenticcre/bin/python -m pip --isolated install --no-index --no-deps --no-compile "$1"; \
    /opt/agenticcre/bin/python -m pip --isolated check

FROM base AS runtime
ARG SOURCE_REVISION
ARG AGENTICCRE_WHEEL_SHA256
LABEL org.opencontainers.image.title="AgenticCRE Base CLI" \
      org.opencontainers.image.source="https://github.com/royerlab/agenticCRE" \
      org.opencontainers.image.revision="${SOURCE_REVISION}" \
      io.agenticcre.wheel.sha256="${AGENTICCRE_WHEEL_SHA256}"

COPY --from=install /opt/agenticcre/ /opt/agenticcre/
ENV PATH="/opt/agenticcre/bin:${PATH}"
WORKDIR /tmp
USER 65534:65534
ENTRYPOINT ["/opt/agenticcre/bin/agenticcre"]
