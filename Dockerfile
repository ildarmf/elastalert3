# syntax=docker/dockerfile:1.7
FROM scratch AS source
COPY requirements.txt setup.py setup.cfg README.md LICENSE /src/
COPY elastalert/ /src/elastalert/

FROM python:3.15.2-slim
ENV TZ=UTC PIP_DISABLE_PIP_VERSION_CHECK=1

# Cache dependencies independently of rule engine changes.
COPY --from=source /src/requirements.txt /tmp/requirements.txt
# hadolint ignore=DL3042
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --no-compile --only-binary=:all: --no-binary=envparse,exotel -r /tmp/requirements.txt

ARG GID=1000
ARG UID=1000
ARG USERNAME=elastalert
RUN groupadd -g "${GID}" "${USERNAME}" && \
    useradd -u "${UID}" -g "${GID}" -M -b /opt -s /sbin/nologin "${USERNAME}" && \
    install -d -m 0700 -o "${UID}" -g "${GID}" /var/lib/elastalert

COPY --from=source /src/LICENSE /usr/share/doc/elastalert3/LICENSE
WORKDIR /opt/elastalert
RUN <<'SH'
set -eu
cat > run.sh <<'SCRIPT'
#!/bin/sh
set -e
elastalert-create-index --config /opt/elastalert/config.yaml
exec elastalert --config /opt/elastalert/config.yaml "$@"
SCRIPT
chmod 0755 run.sh
SH

# Install the local package from a temporary writable mount. Build products
# and the source archive never enter the runtime filesystem.
# hadolint ignore=DL3013,DL3042
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=bind,from=source,source=/src,target=/src,rw \
    python -m pip install --no-compile --no-deps /src && python -m pip check

LABEL org.opencontainers.image.source="https://github.com/ildarmf/elastalert3"
USER ${USERNAME}
ENTRYPOINT ["/opt/elastalert/run.sh"]
