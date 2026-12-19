# A runnable, networked ASTRA userland image. Kernel boot remains a separate
# concern; this image is for application integration and reproducible testing.
FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 ca-certificates curl jq \
    dnsutils iproute2 iputils-ping traceroute \
    binutils file \
    && rm -rf /var/lib/apt/lists/*

COPY apps/ /opt/astra/apps/
COPY runtime/bin/ /usr/local/bin/
RUN chmod 0755 /usr/local/bin/astra-*

USER 65534:65534
WORKDIR /work
ENTRYPOINT ["/usr/local/bin/astra-intel"]
