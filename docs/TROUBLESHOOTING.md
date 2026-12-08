# Troubleshooting

| Symptom | Action |
| --- | --- |
| `python` opens/fails at a Windows Store alias | Install Python 3.12 for host development or use the Docker workflow. Do not modify another project's environment. |
| Docker API access denied from a restricted tool environment | Run authorized Docker commands with the required local permissions. Do not change Windows security settings. |
| Port 5432/6379 already occupied | Keep this project's default host ports 55432/56379 or configure unused ports in root `.env`; preserve other applications. |
| Host PostgreSQL connection waits indefinitely | Use `127.0.0.1` for IPv4-only Docker port bindings. Connections now have bounded timeouts. On this machine `localhost` attempted an unpublished IPv6 address first. |
| MinIO image pull unauthorized/unavailable | This repo builds the official tagged source. Run `docker compose build minio`; do not silently substitute an unknown mirror. |
| MinIO cannot write `/data` | See the scoped volume ownership repair in `DEPLOYMENT.md`; do not delete the volume. |
| `/health` works, `/ready` returns 503 | Inspect the per-service boolean checks and `docker compose ps`. Check credentials, initialized bucket and internal/host service URLs. Error details are deliberately not exposed to clients. |
| Authentication returns a database error after boot | Run the explicit initial migration. Infrastructure readiness checks connectivity, not schema version. |
| A mutation returns `ORIGIN_REJECTED`/`CSRF_FAILED` | Fetch `/api/v1/auth/csrf`, keep its cookie, send its proof in `X-CSRF-Token` plus the allowed Origin, and use cookie credentials. Fetch a fresh proof after session rotation. |
| Provider CLI refuses to run | Supply `--allow-provider-requests` only when authorizing live requests/costs, and configure the backend API key and model. |
| Embedding dimension mismatch | Match the configured dimensions to the actual model output; intentionally reindex into the configuration-specific collection. |
| Tokenizer first-use fails offline | Allow its public vocabulary download once or prewarm the tokenizer in the deployment environment. No AI provider call is involved. |
| Turbopack worker loopback `EACCES` in a sandbox | Run the build with permitted local worker connections or build inside the supplied Docker image. The production build passed in both verified environments. |
| PostgreSQL/Qdrant cases skip | Set explicit `TEST_DATABASE_URL`/`QDRANT_TEST_URL` for disposable test infrastructure. Default tests deliberately avoid live infrastructure. |

Root `.env`, backend `.env`, and frontend `.env.local` are independent runtime contexts. The setup script creates missing files and never overwrites them. Keep manually changed host/container URLs and ports consistent. Do not print or paste secret values when reporting errors.
