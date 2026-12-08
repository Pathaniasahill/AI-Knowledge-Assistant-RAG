# Build the official security release from source: public binary images are unavailable.
FROM golang:1.26-alpine AS build
ARG MINIO_RELEASE=RELEASE.2025-10-15T17-29-55Z
RUN apk add --no-cache ca-certificates git
ENV CGO_ENABLED=0 GOBIN=/out
RUN go install -trimpath -ldflags="-s -w" github.com/minio/minio@${MINIO_RELEASE}

FROM alpine:3.23
RUN apk add --no-cache ca-certificates curl && adduser -D -u 10001 minio \
    && mkdir -p /data && chown minio:minio /data
COPY --from=build /out/minio /usr/local/bin/minio
USER minio
EXPOSE 9000 9001
ENTRYPOINT ["minio"]
CMD ["server", "/data", "--console-address", ":9001"]
