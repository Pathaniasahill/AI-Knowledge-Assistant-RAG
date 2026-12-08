# Database design

This is the target relational design; no application tables or migrations are claimed to exist until Phase 2. PostgreSQL owns resource identity, ownership, job state and active index versions. Use UUID primary keys, timezone-aware timestamps and explicit Alembic migrations.

```mermaid
erDiagram
  users ||--o{ refresh_tokens : owns
  users ||--o{ password_reset_tokens : owns
  users ||--o{ knowledge_bases : owns
  knowledge_bases ||--o{ documents : contains
  documents ||--o{ document_chunks : versions
  documents ||--o{ ingestion_jobs : processes
  users ||--o{ conversations : owns
  knowledge_bases ||--o{ conversations : scopes
  conversations ||--o{ messages : contains
  messages ||--o{ message_citations : cites
  documents ||--o{ message_citations : sources
  document_chunks ||--o{ message_citations : identifies
  messages ||--o{ message_feedback : receives
  users ||--o{ message_feedback : submits
  users ||--o{ ai_usage_logs : incurs
  knowledge_bases ||--o{ ai_usage_logs : scopes
  users ||--o{ evaluation_datasets : owns
  knowledge_bases ||--o{ evaluation_datasets : scopes
  evaluation_datasets ||--o{ evaluation_questions : contains
  evaluation_datasets ||--o{ evaluation_runs : executes
  evaluation_runs ||--o{ evaluation_results : contains
  evaluation_questions ||--o{ evaluation_results : measures
```

## Integrity decisions

- User email uniqueness uses a documented canonical lookup value; preserve display names and case-sensitive credentials. Passwords and refresh/reset tokens are stored as hashes. Refresh families support rotation and reuse revocation.
- Knowledge bases own documents; a document's ownership is derived through its knowledge base rather than redundant uncontrolled ownership columns. Queries enforce that relationship. Conversations, datasets and usage with explicit user IDs must also match their selected knowledge base.
- Document duplicate checks are scoped to knowledge base and checksum under a documented deletion/reupload policy. Chunk uniqueness includes document, index version and chunk index; stable Qdrant IDs make retries idempotent.
- Ingestion jobs record type, stage, progress, retries and sanitized error categories. A durable dispatch record/outbox is introduced with enqueueing rather than trusting an unreliable post-commit publish.
- A document's active index changes only after complete indexing. Keep old citation snapshots meaningful when documents are reindexed or deleted; choose restricted/nullable references or retained source snapshots explicitly before writing migrations.
- Messages own token/latency/status metadata; citations and usage are persisted consistently with the generation lifecycle, including cancellation and partial failures. Feedback uniqueness is scoped to message and actor.
- Evaluation configurations are immutable run snapshots. Persist failed metric calculations as failures/missing metrics, not artificial zeroes.
- Add foreign-key indexes, ownership/listing composite indexes, nonnegative size/token/progress constraints and permitted enum values. Verify actual PostgreSQL rollback and cross-user joins in integration tests.
