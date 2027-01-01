# Same base images, digests and builder/runtime python pairing as
# ../../last-fm/recent-tracks/Dockerfile — see that file for the full
# reasoning. Short version: the builder's python major/minor MUST match the
# distroless runtime's bundled interpreter (3.13), or compiled extensions
# built for one won't load in the other. dependabot.yml only allows digest/
# patch bumps of the builder for that reason; bump both FROM lines together
# by hand when distroless moves to a new interpreter.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS builder
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --target=/app/deps -r requirements.txt

FROM gcr.io/distroless/python3-debian13:nonroot@sha256:ea9e345788506e3b546f48ac256f461ab4c98bd08360878ae27fb1ec500304f0
WORKDIR /app
ENV PYTHONPATH=/app/deps
# Without this, print() is block-buffered (stdout isn't a TTY) and log lines
# only reach Cloud Logging when the buffer fills, i.e. effectively never for
# a short daily run.
ENV PYTHONUNBUFFERED=1
COPY --from=builder /app/deps ./deps
# src/ is flattened into /app, so main.py's sibling imports (sheet, activity, publish)
# resolve from the script's own directory, same as locally.
COPY src/ ./
EXPOSE 8080
CMD ["main.py"]
