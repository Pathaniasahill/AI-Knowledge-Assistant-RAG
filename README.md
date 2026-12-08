# Knowbase AI

**Your knowledge. Connected by intelligence.**

A full-stack knowledge workspace built around private document retrieval, grounded AI answers and verifiable sources. The application uses a modular FastAPI backend and an independent Next.js frontend.

## Current implementation

This is an incremental implementation, not the completed SaaS described in the specification.

- A responsive application shell with light/dark system themes and a real infrastructure status check.
- FastAPI liveness/readiness, request IDs, structured logs, consistent errors and generated OpenAPI.
- Registration, login/logout, current profile, password changes, HTTP-only access/refresh cookies, rotating hashed refresh tokens, reuse revocation, session-bound CSRF and authentication rate limiting.
- Owner-scoped knowledge-base create/list/search/read/update/delete, validated request schemas and PostgreSQL migration `0001`.
- A standalone RAG proof of concept: synthetic PDF generation, PDF/DOCX/TXT/Markdown parsing, token-aware recursive chunking, batched provider embeddings, scoped Qdrant retrieval, bounded context, generation and validated source citations.
- Docker Compose for PostgreSQL, Redis, Qdrant, private MinIO, bucket initialization, API, worker and frontend.
- Deterministic unit and real PostgreSQL/Qdrant integration tests. Live LLM calls have **not** been verified.

Document upload APIs, durable ingestion jobs, application chat/SSE, password-reset delivery, evaluation, analytics and the authenticated product UI remain planned. The worker currently boots and connects to its broker; domain ingestion tasks are not implemented. See [PROGRESS.md](PROGRESS.md) and [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) for exact status.

## Architecture

```mermaid
flowchart LR
  UI[Next.js / TypeScript] --> API[FastAPI routes and controllers]
  API --> Services[Business services]
  Services --> Repos[Owning repositories]
  Repos --> PG[(PostgreSQL)]
  Services --> AI[RAG pipeline and adapters]
  AI --> Vector[(Qdrant)]
  AI --> LLM[Configured AI provider]
  Services --> Files[(Private MinIO)]
  Worker[Celery worker] --> Services
  Redis[(Redis)] --> Worker
```

Backend APIs follow `Routes -> Controllers -> Services -> Repositories -> Models/Database`. A service accesses another model through its service, and all dependent writes share the transaction owned by the entry service. External effects need durable dispatch/recovery; a PostgreSQL rollback cannot undo an LLM or object-store operation.

## Stack and repository

| Application | Technologies |
| --- | --- |
| Frontend | Next.js App Router, React, strict TypeScript, Tailwind CSS, shadcn-compatible primitives, Lucide, Zod, Vitest |
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, Argon2id, PyJWT, Celery, Pytest, Ruff |
| RAG | OpenAI SDK, provider protocols, LangChain text splitters, tiktoken, PyMuPDF, python-docx, Qdrant |
| Infrastructure | PostgreSQL 17, Redis 7, Qdrant 1.18, MinIO, Docker Compose |

```text
frontend/             Next.js application, UI, health client, generated enums and tests
backend/app/          API layers, models, services, infrastructure and AI modules
backend/migrations/   Explicit Alembic migrations
backend/scripts/      Sample generator, opt-in RAG CLI, storage initializer, contract export
backend/tests/        Unit and isolated infrastructure tests
infrastructure/       Official-source MinIO development image
scripts/              Windows environment setup
examples/             Original synthetic sample PDF
docs/                 Architecture, ERD, API, security, setup and full specification
```

## Windows quick start: all Docker

Prerequisites: Docker Desktop running Linux containers, Docker Compose, Git and PowerShell. Local Python and Node installations are optional for this workflow. The first build downloads dependencies and compiles MinIO from its official tagged source; allow several minutes.

Run from the repository root:

```powershell
.\scripts\setup-env.ps1
docker compose build
docker compose up -d postgres redis qdrant minio minio-initializer
docker compose run --rm migrate
docker compose up -d
docker compose ps
```

The setup script generates local random passwords/signing secrets in ignored environment files and preserves existing configuration. Review/change ports in root `.env` before first startup. If existing environment files use different credentials from an already initialized database volume, editing the file does not change that database password; coordinate the change deliberately.

- Application: [http://localhost:3000](http://localhost:3000)
- API reference: [http://localhost:8000/docs](http://localhost:8000/docs)
- Liveness: [http://localhost:8000/health](http://localhost:8000/health)
- Infrastructure readiness: [http://localhost:8000/ready](http://localhost:8000/ready)
- MinIO console: [http://localhost:9001](http://localhost:9001), using the locally generated credentials.

Default PostgreSQL/Redis host ports are **55432/56379**, avoiding the services found on 5432/6379 during setup. All published infrastructure ports bind to `127.0.0.1`. Docker services use their internal service names and standard ports. Qdrant uses 6333/6334 and MinIO uses 9000/9001.

Stop without deleting persisted data:

```powershell
docker compose stop
```

## Windows development: infrastructure in Docker

Install Python 3.12 and Node.js 24 LTS for host development. If `python` resolves to the Windows Store alias, install an actual interpreter or use the full Docker workflow. Do not rely on another project's environment.

```powershell
.\scripts\setup-env.ps1
docker compose up -d postgres redis qdrant minio minio-initializer
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install --require-hashes -r backend\requirements-dev.txt
.\backend\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e backend
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000 --no-access-log
```

In another terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

The backend loads `backend/.env` when launched from `backend/`; the frontend uses `frontend/.env.local`. Root `.env` configures Compose. Run host and container applications on different ports or stop the container frontend/backend before running their host counterparts.

Run the Celery worker in its Linux container:

```powershell
docker compose up -d celery-worker
```

## Core RAG proof of concept

The CLI is a local developer tool; it is not an authenticated document API. Use only synthetic/permitted files. Its explicit user/knowledge-base UUIDs define a local test namespace, not proof of identity. Production authorization belongs in the API and domain services.

Configure backend-only `OPENAI_API_KEY`, `LLM_MODEL`, `EMBEDDING_MODEL` and `EMBEDDING_DIMENSIONS` in `backend/.env`. The default embedding model expects 1536 dimensions. Set `OPENAI_BASE_URL` only for an explicitly chosen compatible endpoint. Compatible providers must support the configured models and request parameters; native Ollama adapters are planned.

The commands below make live provider requests and may incur charges. Nothing runs them automatically:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_sample
.\.venv\Scripts\python.exe -m scripts.rag_poc `
  --file ..\examples\atlas-handbook.pdf `
  --question "How much annual leave can be carried forward?" `
  --user-id 00000000-0000-4000-8000-000000000001 `
  --knowledge-base-id 00000000-0000-4000-8000-000000000002 `
  --allow-provider-requests
```

Add `--local-vectors .data/qdrant` to use Qdrant's local persistent engine. Without it, the configured server is used. Tokenizer vocabulary downloads once on first use. Collection fingerprints include provider/model/dimensions/chunk settings, and deterministic chunk IDs prevent duplicate inserts on identical retries. CLI upserts are not a substitute for the planned durable, version-coordinated ingestion workflow.

## Validation

From `backend/`:

```powershell
.\.venv\Scripts\ruff.exe check app scripts tests migrations
.\.venv\Scripts\ruff.exe format --check app scripts tests migrations
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\alembic.exe upgrade head --sql
.\.venv\Scripts\python.exe -m scripts.export_contracts
```

By default, PostgreSQL, remote-Qdrant and Redis integration cases skip. Opt in to **disposable test infrastructure** using `TEST_DATABASE_URL`, `QDRANT_TEST_URL`, and `TEST_REDIS_URL`. Tests create randomly named schemas/collections/keys, run migrations and model-drift checks, and clean up only those test-owned namespaces. For this repository's local configuration:

```powershell
.\.venv\Scripts\python.exe -c "import os,pytest; from app.core.config import Settings; s=Settings(); os.environ['TEST_DATABASE_URL']=s.database_url.replace('@localhost:', '@127.0.0.1:'); os.environ['QDRANT_TEST_URL']='http://127.0.0.1:6333'; os.environ['TEST_REDIS_URL']=s.redis_url.replace('localhost','127.0.0.1'); raise SystemExit(pytest.main(['-q']))"
```

This does not use paid AI providers. Actual PostgreSQL tests verify rollback and committed session revocation; serial tests do not prove every possible concurrent deployment race. AI fixtures are confined to tests and do not establish live answer quality.

Alternatively, run the full deterministic suite in Linux containers from the repository root:

```powershell
docker compose run --build --rm backend-tests
```

From `frontend/`:

```powershell
npm run lint
npm run typecheck
npm test
npm run build
```

Python dependencies are hash-locked in `requirements.txt` and `requirements-dev.txt`; frontend uses `package-lock.json` and `npm ci`. Regenerate Python locks with the `uv pip compile` commands recorded at the top of those files after an intentional dependency update. Export backend OpenAPI/enums after contract changes and include the generated output in frontend-only builds.

## Documentation and limitations

Read [architecture](docs/ARCHITECTURE.md), [database design](docs/DATABASE.md), [API usage](docs/API.md), [RAG behavior](docs/RAG_PIPELINE.md), [security](docs/SECURITY.md), [deployment](docs/DEPLOYMENT.md), and [troubleshooting](docs/TROUBLESHOOTING.md). The full product scope is in [the specification](docs/PROJECT_SPECIFICATION.md).

Current Compose settings are for local development. Production deployment, provider-backed evaluation, hybrid search, reranking, benchmarks and the full document-to-chat product workflow are unfinished. No benchmark improvements or production-readiness claims are made.
