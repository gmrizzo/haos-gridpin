FROM ghcr.io/gridpin/gridpin:engine-0.12.0@sha256:e50de2f0ed5e330e23aad5b922c56a635cdaf5cd34d35a4a572ad3c04e2e2b51 AS engine-amd64

FROM python:3.15-slim-trixie@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d AS base

FROM base AS engine-arm64
ADD --checksum=sha256:d76a4a66483a892137744222c293b9ac1ebb51b1548ec84cef2121021bdaf6a8 \
    https://github.com/gridpin/gridpin/releases/download/v0.12.0/gridpin-aarch64-unknown-linux-musl.tar.gz /tmp/gridpin.tar.gz
RUN mkdir -p /tmp/gridpin /usr/share/doc/gridpin \
    && tar -xzf /tmp/gridpin.tar.gz -C /tmp/gridpin \
    && install -m 0555 /tmp/gridpin/gridpin /usr/local/bin/gridpin \
    && mv /tmp/gridpin/LICENSE /tmp/gridpin/THIRDPARTY.yml /usr/share/doc/gridpin/ \
    && if [ -f /tmp/gridpin/NOTICE ]; then mv /tmp/gridpin/NOTICE /usr/share/doc/gridpin/; fi

FROM engine-${TARGETARCH} AS engine

FROM base AS runtime-amd64
LABEL io.hass.arch="amd64"

FROM base AS runtime-arm64
LABEL io.hass.arch="aarch64"

FROM runtime-${TARGETARCH}
ARG BUILD_VERSION=0.1.0
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
COPY --from=engine /usr/local/bin/gridpin /usr/local/bin/gridpin
COPY --from=engine /usr/share/doc/gridpin/ /usr/share/doc/gridpin/
COPY start.py /usr/local/lib/ha-gridpin/start.py

LABEL io.hass.type="app" \
      io.hass.version="${BUILD_VERSION}" \
      org.opencontainers.image.title="GridPin for Home Assistant OS" \
      org.opencontainers.image.source="https://github.com/gmrizzo/haos-gridpin" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="${BUILD_VERSION}"

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD ["/usr/local/bin/gridpin", "serve", "--probe", "http://127.0.0.1:8080/health"]
ENTRYPOINT ["python3", "-u", "/usr/local/lib/ha-gridpin/start.py"]
