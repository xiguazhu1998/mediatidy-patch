# MediaTidy license bypass — rebuilds the official image with a patched binary.
#
# The public Docker Hub mirror used by this host may return 401; tag local copies:
#   docker tag <amd64-image-id> mediatidy-base:amd64
#   docker tag <arm64-image-id> mediatidy-base:arm64
# Then:
#   docker build --build-arg BASE=mediatidy-base:amd64 -t mediatidy:patched .
#   docker build --build-arg BASE=mediatidy-base:arm64 -t mediatidy:patched .
#
# Or if Docker Hub works on your host, use the upstream tag directly:
#   docker build --build-arg BASE=murongyun574/mediatidy:latest -t mediatidy:patched .
ARG BASE=mediatidy-base:amd64
FROM ${BASE}

COPY patch_mediatidy.py /tmp/patch_mediatidy.py
RUN python3 /tmp/patch_mediatidy.py /app/mediatidy \
    && rm -f /tmp/patch_mediatidy.py
