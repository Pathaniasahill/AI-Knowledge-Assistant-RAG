# Local deployment

Use the Windows setup and startup sequence in [README.md](../README.md). Compose uses a dedicated `knowbase-ai` project, named volumes, internal service names, non-root application images and localhost-bound published ports. Existing unrelated services are not modified.

Database migrations are explicit: `docker compose run --rm migrate`. The backend never runs ORM schema synchronization. Bucket initialization is an idempotent one-shot service; it creates a private bucket without granting anonymous access. PostgreSQL/Redis health gates startup, MinIO health gates bucket initialization, and the backend readiness probe checks Qdrant's real API because its minimal image does not include curl/wget.

The worker image is shared with the backend and runs in Linux for Windows compatibility. It currently establishes broker connectivity but has no document ingestion/evaluation tasks. Changing app code requires rebuilding the backend image and recreating backend/worker containers.

## MinIO source build

An official registry image pull returned 401 during setup. The project builds `github.com/minio/minio@RELEASE.2025-10-15T17-29-55Z` using Go modules and their checksum verification. The official [security release](https://github.com/minio/minio/releases/tag/RELEASE.2025-10-15T17-29-55Z) documents the update and source installation. The repository is archived; evaluate maintenance, licensing (AGPLv3), least-privilege credentials and a supported S3-compatible deployment before production use.

The first MinIO build takes longer than an ordinary image pull. New volumes inherit `/data` ownership from the image. For a volume created by an earlier development image with incorrect ownership, repair **only this project's MinIO volume** without deleting its contents:

```powershell
docker compose run --rm --no-deps --user root --entrypoint chown minio -R 10001:10001 /data
docker compose up -d minio
```

## Production work remains

Before production, complete the product phases and end-to-end tests, configure TLS/reverse-proxy origins and trusted client-IP handling, private storage policies/application credentials, independent signing/key rotation, migrations/backup/restore procedures, durable dispatch, quotas, observability, image/dependency review and resource limits. Select the production object-store deployment deliberately. No cloud account is provisioned, no paid service is deployed, and no automatic deployment workflow is configured.
