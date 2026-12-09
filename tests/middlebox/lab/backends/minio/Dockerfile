# MinIO community edition at its last community release tag. Upstream is archived and publishes no
# official image for this tag, so build it from source (profile "minio" in docker-compose.yml).
FROM golang:1.25 AS build
ARG MINIO_TAG=RELEASE.2025-10-15T17-29-55Z
RUN git clone --depth 1 --branch ${MINIO_TAG} https://github.com/minio/minio /src
WORKDIR /src
RUN CGO_ENABLED=0 go build -trimpath -o /minio .

FROM gcr.io/distroless/static-debian12
COPY --from=build /minio /usr/bin/minio
ENTRYPOINT ["/usr/bin/minio"]
