# Knowbase AI development plan

The product scope is in `docs/PROJECT_SPECIFICATION.md`; coding boundaries are in `AGENTS.md`. Work proceeds incrementally. A checked task means its stated verification passed, not simply that files exist. See `PROGRESS.md` for the latest evidence and blockers.

## Architecture decisions

- Modular monolith with independent Next.js/TypeScript frontend and FastAPI/Python backend. Routes register controllers; controllers validate HTTP inputs and delegate to services; model-owning services use only their corresponding repository.
- PostgreSQL is the source of truth for ownership, documents, jobs, conversations, usage, and evaluations. SQLAlchemy models and explicit Alembic migrations manage persistence. UUIDs, timezone-aware timestamps, foreign keys, uniqueness, and ownership-scoped queries protect integrity.
- Private MinIO stores original files, Qdrant stores versioned vectors and source text, Redis brokers Celery jobs. Workers use fresh database sessions. Database transactions do not pretend to roll back external services; use durable dispatch and retry/compensation where required.
- Separate generation and embedding providers support OpenAI-compatible endpoints. Provider credentials are optional at startup and required at operation time. No production mock responses. Semantic retrieval precedes hybrid retrieval/reranking.
- Cookie authentication uses short-lived access JWTs, rotating hashed refresh tokens, CSRF protection, and explicit CORS. Authenticated user and knowledge-base scope must reach every persistence, retrieval, file, job, and cache boundary.
- Start with a minimal honest frontend and verify RAG before complex UI. Charts and dashboard values must come from actual persisted activity.

## Phase 0: repository and infrastructure

- [ ] Inspect repository, runtimes, Docker, and occupied ports; preserve existing files.
- [ ] Initialize strict Next.js frontend, reusable UI primitives, lint/type/build configuration.
- [ ] Initialize FastAPI backend, validated settings, centralized errors, request IDs, structured logs, liveness/readiness, and Celery entry point.
- [ ] Configure PostgreSQL, Redis, Qdrant, private MinIO and bucket initialization, backend, frontend, and worker in Compose.
- [ ] Add example environment files, ignore rules, Dockerfiles, dependency locks, and Windows setup documentation.
- [ ] Start services and verify infrastructure connectivity and frontend/backend checks.

## Phase 1: core RAG proof of concept

- [ ] Generate a synthetic PDF and extract text with page metadata; report OCR-required/empty/invalid inputs clearly.
- [ ] Implement token-aware recursive chunking with overlap and stable source identifiers.
- [ ] Add configurable, batched embedding and generation provider interfaces with timeouts/retries and dimension checks.
- [ ] Create/version a Qdrant collection; upsert scoped vectors; retrieve only the specified user/knowledge base/document/index.
- [ ] Construct bounded context and a centralized grounding prompt; validate source identifiers returned by generation.
- [ ] Provide an opt-in standalone PDF-to-answer CLI with citations; verify deterministic behavior without paid requests.
- [ ] Verify a configured live provider separately; do not mark it verified without real evidence.

## Phase 2: backend foundation

- [ ] Implement user, refresh/reset token, knowledge-base, document/chunk/job, conversation/message/citation/feedback, usage and evaluation models and Alembic migrations.
- [ ] Implement registration, login/logout, refresh rotation/reuse detection, profile, password changes/reset infrastructure, CSRF, rate limits, and role enforcement.
- [ ] Implement owner-scoped knowledge-base CRUD with validation/pagination and consistent response contracts.
- [ ] Implement document upload/metadata/status/preview/retry/reindex/delete APIs, storage validation, duplicate detection, and durable job dispatch.
- [ ] Generate browser-safe frontend API types/enums from the backend contract.
- [ ] Verify real PostgreSQL transactions and cross-user denial using isolated infrastructure.

## Phase 3: document ingestion

- [ ] Connect storage, parser/chunker/embedding/vector adapters through ingestion services.
- [ ] Implement Celery stages, persisted job progress, transient backoff, timeouts, idempotency and recovery.
- [ ] Make versioned reindex activation atomic and cleanup durable; handle deletion/job races.
- [ ] Test partial failures, repeated delivery, scanned files, provider/database outages and cleanup.

## Phase 4: RAG chat

- [ ] Implement conversation CRUD/history, scoped retrieval, prompts, citations, usage and message persistence.
- [ ] Implement authenticated fetch-based POST SSE with documented events, disconnects, cancellation, partial results and duplicate protection.
- [ ] Test ownership, context limits, unanswerable queries, citation rejection, and streaming errors.

## Phase 5: frontend product

- [ ] Public landing/authentication/reset pages and protected application layout.
- [ ] Real dashboard, knowledge-base workspace, uploads, document states/preview and settings.
- [ ] Responsive three-panel streaming chat, history, citations, feedback and safe Markdown rendering.
- [ ] Accessible forms, loading/empty/error states, light/dark mode, shared components and component/end-to-end tests.

## Phase 6: advanced AI and evaluation

- [ ] Bounded conversational rewriting and history; optional summarization.
- [ ] Dense/sparse hybrid retrieval with reciprocal rank fusion and optional reranking.
- [ ] Evaluation datasets, questions, reproducible batch runs, results and comparison dashboard.
- [ ] At least 30 synthetic questions; distinguish deterministic retrieval metrics, reference-based metrics, and LLM-judged metrics. Report metric failures explicitly.

## Phase 7: reliability and security

- [ ] Deterministic tenant-isolation and prompt-injection regression tests.
- [ ] Authentication/file/preview hardening, request/concurrency/usage limits and log redaction.
- [ ] Worker recovery, transactional dispatch, cancellation and destructive-race verification.
- [ ] Focused performance checks and documented limits.

## Phase 8: deployment and portfolio

- [ ] CI for frontend lint/types/tests/build, backend Ruff/types/Pytest/migrations, Compose and Docker builds.
- [ ] Reproducible production configuration and deployment instructions without automatic paid deployment.
- [ ] Measured benchmark scripts/results, permitted demo data, architecture/ERD/pipeline/security/evaluation/troubleshooting/interview documentation.
- [ ] Verify the specification's full end-to-end definition of done; publish known limitations and remaining work.
