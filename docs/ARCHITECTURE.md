# Architecture

Knowbase AI begins as a modular monolith. HTTP and Celery are separate entry points into the same backend services, so authorization and business rules are reusable. Deployment boundaries follow resource needs without inventing microservices.

```mermaid
flowchart LR
  Browser[Next.js browser UI] -->|Cookies + CSRF / REST + POST SSE| Routes[FastAPI routes]
  Routes --> Controllers[Controllers and Pydantic schemas]
  Controllers --> Services[Domain and orchestration services]
  Services --> Repositories[One repository per relational model]
  Repositories --> PG[(PostgreSQL)]
  Services --> Adapters[AI and external adapters]
  Adapters --> Qdrant[(Qdrant)]
  Adapters --> MinIO[(Private MinIO)]
  Adapters --> Provider[Configured LLM and embedding providers]
  Services --> Dispatch[Durable job dispatch]
  Dispatch --> Redis[(Redis broker)]
  Redis --> Worker[Celery worker]
  Worker --> Services
```

Controllers translate validated transport data and trusted identity into service calls. Services handle state transitions and dependent-write transaction ownership. Model-specific repositories own queries; crossing models requires calling their services with the same unit of work. Dependencies/middleware and workers must not bypass these boundaries.

The initial tenant is an individual user. Knowledge bases form additional query scopes. Client-selected IDs never establish ownership. Enforce scope in relational queries, vector payload filters, private file access, jobs and cache keys. Authorization remains independent of LLM prompts.

Documents use stable chunk identifiers and versioned indexes. Ingestion does not expose a partially built index. Activate a complete version in PostgreSQL and filter retrieval against ready documents and their active version. External systems require idempotent writes, durable dispatch and explicit cleanup/recovery because PostgreSQL cannot roll back an object-store or provider call.

Runtime configuration owns model names, dimensions, budgets, URLs, timeouts and credentials. The application can boot without AI credentials; requested AI operations must fail clearly until configured. Deterministic test doubles never serve production answers.

Phase 0 establishes runtime health and configuration. Phase 1 proves PDF extraction, token-aware chunking, embeddings, vector retrieval, grounding and citations before product UI. The standalone proof of concept is a local developer tool, not an authenticated multi-user API.
