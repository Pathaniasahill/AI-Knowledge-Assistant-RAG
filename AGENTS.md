# KNOWBASE AI project rules for coding agents

Read this file before planning or editing this repository. It adapts the user's Novixer engineering rules to KNOWBASE AI's Python/FastAPI backend and Next.js frontend. All paths are relative to the repository root. Explicit user instructions take precedence; record requested changes to these conventions here.

The full supplied product requirements are preserved in `docs/PROJECT_SPECIFICATION.md`. Use that document for features, implementation phases, API contracts, and the product definition of done. This file governs coding conventions when descriptive examples in the specification are less strict, particularly the mandatory backend layers.

## Workflow

- **WORK-001:** Read the affected route, controller, schema, service, repository, model, frontend consumer, and nearest tests before changing a feature. Follow the established naming conventions and inspect relevant feature documentation under `docs/`.
- **WORK-002:** These rules apply to new and changed code. Do not copy existing violations or claim that untouched code complies. Correct affected paths within the task and report larger remaining gaps without rewriting unrelated modules.
- **WORK-003:** Preserve unrelated staged and unstaged changes. Commits, pushes, and reversions of others' edits require an explicit user request. Do not run destructive Git operations.
- **WORK-004:** Before application implementation, inspect installed runtimes and tooling, establish the architecture and database relationships, and create `DEVELOPMENT_PLAN.md` and `PROGRESS.md`. Follow the specification's phases: foundation, basic RAG proof of concept, backend, ingestion, chat, frontend, advanced AI, reliability, and deployment. Keep the plan and progress current.
- **WORK-005:** Distinguish Planned, In progress, Implemented, Verified, and Blocked in `PROGRESS.md`. Generated files alone do not establish completion. Record verification commands, outcomes, and unresolved limitations; do not claim live-provider or infrastructure verification without running it.
- **WORK-006:** Keep changes focused, reusable, typed, and maintainable. Explain non-obvious flows and important architectural decisions. Avoid unnecessary abstraction layers, duplicate utilities, and placeholder business logic presented as complete functionality.
- **WORK-007:** Normalize identity/search fields to UPPERCASE before storage and lookup only where the field's documented contract permits it. Do not blanket-uppercase input: preserve UUIDs, serialized enum values, credentials, case-sensitive identifiers, display text, document contents, and prompts. Define and apply each field's normalization consistently.
- **WORK-008:** Use Windows-compatible PowerShell setup commands. Preserve useful configuration, verify changing framework APIs against official documentation when needed, and use stable, reproducible dependencies. Prefer a modular monolith; introduce additional services only for a demonstrated requirement.

## Repository placement and stack

Keep separately maintainable applications in `frontend/` and `backend/`. Do not place application code at the root or create parallel Novixer/Cubixer directories. The tree below defines placement as features are implemented; it does not mean these modules already exist.

```text
frontend/
  app/                        Next.js App Router pages, layouts, route groups
  components/ui/              Shared UI primitives
  components/common/          Shared composed UI
  components/<feature>/       Reusable feature components
  features/                   Feature-specific client behavior
  services/                   Feature API clients
  hooks/                      Reusable hooks
  store/                      Redux Toolkit client state
  lib/                        Browser-safe helpers and shared configuration
  schemas/                    Reusable Zod form schemas
  types/                      Domain types and generated API contracts
  public/                     Public application assets
  tests/                      Frontend and end-to-end tests
backend/
  app/
    main.py                   Application composition and router registration
    routes/                   Endpoint declarations and dependency attachment
    controllers/              HTTP boundary, validation, service delegation
    services/                 Business logic and service orchestration
    repositories/             One owning repository per persisted model
    models/                   SQLAlchemy entities, constraints, relationships
    schemas/                  Pydantic request and response contracts
    enums/                    Pure authoritative domain enum definitions
    core/                     Configuration, database/session infrastructure,
                              security, errors, logging
    dependencies/             Dependency injection and authenticated context
    middleware/               Request middleware
    integrations/             External service adapters
    ai/                       Parsers, chunking, embeddings, vector store,
                              retrieval, reranking, providers, prompts,
                              pipelines, evaluation
    workers/                  Celery jobs and worker entry points
    utils/                    Pure reusable helpers
  migrations/                 Alembic migrations
  scripts/                    Development and operational scripts
  tests/unit/                 Isolated unit tests
  tests/integration/          Disposable-infrastructure integration tests
  tests/evaluation/           Retrieval and AI evaluation tests
infrastructure/               Infrastructure configuration
docs/                         Architecture, contracts, setup, feature guides
examples/                     Synthetic or publicly permitted sample data
.github/workflows/            CI workflows
```

- **STACK-001:** Frontend: Next.js App Router, React, strict TypeScript, Tailwind CSS, shadcn/ui, Lucide, React Hook Form, Zod, and Recharts. Use Redux Toolkit for appropriate global client state and one server-state cache (TanStack Query or RTK Query); do not duplicate server data in Redux.
- **STACK-002:** Backend: Python, FastAPI, Pydantic, SQLAlchemy 2.x, Alembic, Uvicorn, Celery, Redis, and Pytest. PostgreSQL owns relational data, Qdrant owns vector retrieval, and private MinIO storage owns original documents. Keep AI/RAG modules inside the backend.
- **STACK-003:** Adapt Novixer patterns to this stack. Do not import its Express request/response types, Sequelize, `cubixer-core`, `validateQueryParams`, clinic middleware, or legacy frontend validation hooks. Their architectural intent is implemented here through Pydantic, SQLAlchemy, and reusable Zod/React Hook Form validation.

## Backend boundaries (mandatory)

```text
Routes -> Controllers -> Services -> Repositories -> Models/Database
```

- **BE-001 - Routes:** Define paths, HTTP methods, response contracts, required authentication/authorization/upload dependencies, and controller mappings. No business logic, database queries, repository calls, or inline service calls. Prefer direct FastAPI controller registration or a minimal forwarding handler where the framework requires one.
- **BE-002 - Controllers:** Own the HTTP boundary: validated input, relevant headers/cookies, trusted authentication context, service delegation, and HTTP/SSE/file responses. Use centralized error handling and response schemas. No business calculations, database lookups, SQLAlchemy queries, or repository imports. Pydantic validation declared on a registered controller signature may run through FastAPI before controller invocation; do not duplicate that validation manually.
- **BE-003 - Services:** Own business rules, calculations, state transitions, database-dependent existence/ownership/duplicate checks, and orchestration. Accept explicit validated data and trusted context, not FastAPI `Request` or `Response` objects. Keep reusable business logic out of controllers and repositories.
- **BE-004 - Ownership:** A model-owning service may call only its corresponding repository. Access another model through its service: `DocumentService -> KnowledgeBaseService -> KnowledgeBaseRepository`, never `DocumentService -> KnowledgeBaseRepository`. Orchestration services without a model use other services and do not receive an invented repository. Avoid circular service dependencies.
- **BE-005 - Repositories:** Maintain one owning repository per persisted model. All application SQLAlchemy/raw SQL queries belong here. Do not introduce duplicate or aggregate repositories to bypass model ownership. Necessary joins must preserve ownership predicates and remain part of the owning model's query; foreign-model operations belong to that model's service/repository. Repositories own persistence mechanics, not HTTP behavior or business policy.
- **BE-006 - Models:** Define entities, fields, relationships, indexes, and constraints. Keep workflows out of models. Change the affected model, owning repository, Alembic migration, service, schemas, generated contracts, and relevant verification together. Keep historical migrations stable; use migrations rather than automatic production schema synchronization.
- **BE-007 - Other entry points:** Authentication dependencies, workers, scripts, and AI pipelines must use the same service boundaries for application data. Do not hide queries in middleware, utilities, controllers, or worker tasks. Session/transaction setup is infrastructure and may be used by services as described below.

## Request validation and API contracts

- **VAL-001:** Every new or changed controller must use reusable Pydantic schemas and FastAPI parameter/dependency declarations for all accepted body, query, path, consumed client-controlled header, and cookie inputs before service delegation. Validate nested objects. Type annotations or frontend validation alone are insufficient.
- **VAL-002:** Declare required/optional status, object/container shape, meaningful nonblank strings, inclusive character/word limits, numeric ranges, integer-only values, enums, UUIDs, dates, regex formats, pagination bounds, and request-level cross-field consistency where applicable. Use actual business/model constraints. Preserve leading-zero digit identifiers as strings. Guard against unintended coercion where strict types are required.
- **VAL-003:** Allowlist accepted fields. Prefer rejecting unknown body fields with Pydantic `extra="forbid"`; if a documented contract ignores extras, strip them deliberately. Explicitly bind accepted query/header/cookie fields and forward only validated declared values. Never mass-assign raw input or silently omit documented optional fields.
- **VAL-004:** Normalize only as permitted by the API contract. Put database-dependent checks, authorization decisions, duplicate detection, and permitted state transitions in services. Validation must not permit client-controlled changes to IDs, ownership, roles, or internal processing fields.
- **API-001:** Use `/api/v1` for application APIs, accurate OpenAPI schemas, consistent pagination/filtering/sorting, and appropriate HTTP status codes. Normal success responses use `success`, `message`, and `data`; errors use `success: false` and `error` containing `code`, `message`, and `request_id`. Streaming, downloads, and health endpoints may use native formats. Adapt framework-generated errors centrally so they follow the documented contract.

## Centralized enums and fixed domain values

- **ENUM-001:** Define fixed domain vocabularies once, grouped by domain under `backend/app/enums/`, using pure string-valued Python enums. Use descriptive PascalCase names and UPPER_SNAKE_CASE members with explicit wire values. Search existing definitions before adding values. No database access or runtime-data loading in enum modules.
- **ENUM-002:** Use enum members for statuses, roles, actions, modes, categories, reason codes, and other finite choices across schemas, services, repositories, model constraints, defaults, and normal test fixtures. Avoid scattered domain string literals, repeated string unions, and independent inline lists. Use shared constants for reusable values that are not domain vocabularies.
- **ENUM-003:** Derive full allowed-value sets from enums. Define and reuse named subsets when only some members are accepted; never broaden an endpoint just to reuse a full enum. Keep display labels separate and keyed by members. Filter sentinels such as `all` must not become persisted domain values.
- **ENUM-004:** Frontend consumers use browser-safe types and runtime enum values generated from the authoritative API/OpenAPI contract. Do not maintain independent handwritten copies or import Python/server/database dependencies into browser code. Keep generated contracts available to frontend-only builds and regenerate them when the source changes. Static types do not replace runtime Pydantic or Zod validation.
- **ENUM-005:** Preserve existing serialized spellings and casing. Coordinate changed/removed values with compatibility handling and migrations. Update every affected schema, allowed subset, service branch, repository/model constraint, frontend option/label, and relevant test together. Deliberately invalid input strings and independent wire-contract assertions are allowed in tests.

## Transactions and external effects

- **TX-001 - Ownership:** Use one SQLAlchemy session and transaction for dependent writes, including associations, state/history changes, and cleanup metadata. The entry service owns the transaction through shared session/unit-of-work infrastructure. A supplied parent transaction must be reused. Account for SQLAlchemy autobegin; do not accidentally start conflicting or independent transactions. Simple independent operations do not need additional orchestration transactions.
- **TX-002 - Propagation:** Pass the same transaction-bearing session/unit of work through every participating service and repository, including reads used by the operation, writes, bulk changes, and transactional success audit records. Do not silently drop it. Do not share an `AsyncSession` across concurrently executing tasks.
- **TX-003 - Completion:** Only the transaction owner commits or rolls back. Prefer a managed transaction scope; await all work and propagate nested failures so the operation rolls back. Repositories and nested services must not commit independently or swallow failed writes as partial success.
- **TX-004 - External work:** PostgreSQL rollback cannot undo MinIO/Qdrant/LLM calls or Celery delivery. Keep database transactions bounded. Use durable outbox dispatch or documented retry/reconciliation/compensation as appropriate for external effects. Workers own fresh sessions/transactions and never reuse completed request sessions.
- **TX-005 - Verification and audit:** Verify identical session propagation, commit ownership, failure rollback, and no independent child commits. Disposable-database tests establish real atomic rollback; mock assertions alone do not. Keep success mutation audit records tied to successful writes, distinguish failure logs, and redact secrets and unnecessary personal data.

## User and knowledge-base isolation (required)

- **TENANT-001:** The initial ownership boundary is the authenticated user and that user's knowledge bases. Do not copy Novixer's company-schema/clinic model or assume organization sharing exists. Derive identity from the verified backend session, never a frontend-supplied user ID, selected first/default user, or email domain.
- **TENANT-002:** Send authenticated requests through the feature API client with the required cookies and CSRF protection. Validate any client-selected knowledge base, conversation, document, chunk, job, or evaluation target against current ownership. Reject missing or mismatched context. Backend authorization is mandatory even when frontend routes are protected.
- **TENANT-003:** Enforce ownership at actual data boundaries for reads, counts, search, writes, imports/exports, joins, previews/downloads, and nested associations. Verify linked records belong to the same authorized user and knowledge base; a parent filter alone does not secure every joined resource. Never let payloads overwrite ownership or resource IDs.
- **TENANT-004:** Carry explicit authorized user/knowledge-base context through jobs, retries, AI requests, cache keys, object storage access, and audit records. Recheck scope when processing retained jobs/resources. Qdrant retrieval must filter user, knowledge base, ready documents, and active index versions. Secure private service endpoints; document genuinely global reference data exceptions.
- **TENANT-005:** Enforce administrative roles in backend code without allowing self-elevation. Any future cross-user/team access requires explicit membership/resource authorization rather than weakened ownership filters. Verify cross-user denial with deterministic tests.

## Frontend rules

- **FE-001 - Reuse:** Search existing components, hooks, schemas, and helpers first. Reuse or extend shared inputs, buttons, icons, dialogs, tables, and repeated behaviors. Keep page files focused on composition and page-specific state. Keep database access and business decisions in the backend.
- **FE-002 - Continuity:** Preserve established styling, spacing, interactions, accessibility, loading/empty/error states, and shared component compatibility. Use the chosen icon library and design system consistently. Support responsive layouts and light/dark themes as specified.
- **FE-003 - Validation:** Use reusable Zod schemas and React Hook Form rules for inputs, textareas, and other controls. Define required/type/length/word/numeric/integer/format constraints from actual API/model contracts. Reuse the same validation for display and submission; validate the complete form, including untouched fields, before requests. Stop invalid submissions, display accessible errors, and preserve user input.
- **FE-004 - Data flow:** Use typed feature API clients and the chosen API caching layer. Do not put business rules in components or duplicate server state in Redux. Keep secrets and provider keys backend-only. Render retrieved content and AI Markdown safely as untrusted content.

## AI, background work, security, and verification

- **AI-001:** Centralize provider/model configuration, prompts, token budgets, chunking, and retrieval settings. Keep LLM, embedding, and optional reranker interfaces separate. Model changes must trigger a controlled reindexing strategy with dimension validation and active index versions.
- **AI-002:** Treat documents/retrieved text as untrusted data. Enforce authorization independently of prompts; do not grant the LLM privileged database, shell, or external-action tools. Validate backend-generated citations against retrieved authorized sources. Bound history, context, generation length, concurrency, and usage costs.
- **AI-003:** Use asynchronous ingestion and evaluation jobs with explicit ownership, progress, idempotency, bounded retries/backoff, and recovery. Stable chunk/vector identifiers must prevent duplicates on redelivery. Keep incomplete reindexes hidden and coordinate deletion across database rows, vectors, files, and jobs.
- **AI-004:** Document the SSE event contract (`message_start`, `retrieval_complete`, `text_delta`, `citations`, `usage`, `message_complete`, `error`). Handle cancellation, disconnects, partial persistence, and duplicate submissions. Do not automatically retry generation in ways that duplicate messages or provider charges.
- **SEC-001:** Use secure password hashing, JWT access tokens, hashed rotating refresh tokens, HTTP-only cookies, CSRF protection, explicit CORS, revocation, and rate limits. Centralize configuration/errors/logging; redact passwords, tokens, keys, and confidential content. Validate startup configuration and distinguish liveness from readiness.
- **SEC-002:** Validate upload size, MIME/signature, and supported formats; use generated storage keys and private buckets with authorized previews/downloads. Never commit `.env` secrets, uploads, private documents, real user data, or generated runtime storage. Provide documented `.env.example` files.
- **TEST-001:** Before adding tests, study the nearest completed suites. Run focused formatting, lint, type, and relevant automated checks for changed behavior; include full build/CI checks when appropriate. Cover validation boundaries, successful flows, ownership denial, transaction failure, idempotent retries, and affected contracts rather than mirroring implementation details.
- **TEST-002:** Use mocks or disposable test infrastructure. Do not run live migrations or destructive database operations without explicit authorization. Explain the limits of isolated tests for real database concurrency and deployed end-to-end behavior.
- **TEST-003:** Use clearly identified mock AI providers in deterministic automated tests only. The app must start without an AI key and report a clear configuration error when an unconfigured provider is requested. Do not fabricate production responses, analytics, evaluation scores, or benchmark improvements. Keep live-provider tests/evaluations opt-in with explicit configuration; do not automatically incur paid-provider charges.
- **TEST-004:** The supplied Novixer text references `TEST-007` but does not include its definition. Do not invent a restriction from that reference; use this project's explicit specification and the verification rules above.
- **OPS-001:** Use Docker Compose with persistent volumes, internal networking, explicit migrations/bucket initialization, health checks, and configurable ports. Inspect conflicts before starting services; bind internal host-access ports to localhost. Prefer Linux containers for Celery on Windows. Document both infrastructure-only Docker development and full Compose startup.
