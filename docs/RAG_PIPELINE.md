# RAG proof of concept

The current pipeline runs through `backend/scripts/rag_poc.py`; no public RAG HTTP endpoint exists yet.

```mermaid
flowchart TD
  File[Permitted local PDF / DOCX / TXT / MD] --> Parse[Validate and extract text with source metadata]
  Parse --> Chunk[Recursive token-aware chunks with overlap]
  Chunk --> Embed[Batch embeddings through provider protocol]
  Embed --> Index[Stable scoped Qdrant points in a configuration-specific collection]
  Question[Question] --> Query[Query embedding]
  Query --> Retrieve[Filter user / KB / document / version / ready status / model]
  Index --> Retrieve
  Retrieve --> Budget[Select whole passages within context token budget]
  Budget --> Prompt[Grounding prompt and backend source IDs]
  Prompt --> Generate[Configured LLM provider]
  Generate --> Validate[Reject missing or unknown citations]
  Validate --> Answer[Answer with used source metadata and provider-reported usage]
```

Default experimental chunk settings are 500 tokens with 100 overlap. PDF chunks retain real page numbers; DOCX uses headings and table text without inventing page numbers. Scanned/empty PDFs report OCR requirements; OCR is not implemented. Stable IDs include scope, index version, checksum, position and text.

The embedding adapter batches requests, checks result indexes/counts, rejects non-finite/zero/dimension-mismatched vectors, and delegates transient retries/backoff to the SDK. Model/provider/dimension/chunk settings fingerprint the collection name to prevent accidental reuse of an incompatible vector space.

Qdrant filtering is enforced before context construction and adapter results are checked again against the expected scope. Only whole source records that fit the configured context budget are included. Each receives a backend-assigned `S1`, `S2`, etc. Source text is serialized as JSON data, never treated as privileged instructions. Prompt rules alone cannot guarantee injection resistance; there are no privileged model tools.

If no usable context remains, the pipeline returns an explicit insufficient-context result without generation. The prompt specifies the same exact refusal for an unanswerable query. Supported answers must reference retrieved identifiers. The backend rejects unsupported identifiers or an answer with no citations, while accepting the defined insufficient-context result. Valid identifiers establish source membership, not factual entailment; evaluation and semantic grounding checks remain future work.

The proof of concept prepares all embeddings before a document upsert. It does not implement PostgreSQL document/job state, durable dispatch, recovery, active-version activation, cancellation, streaming or message persistence. Do not expose the developer CLI as a multi-user service. Those requirements belong to Phases 2–4.

Deterministic tests use explicitly test-only embeddings/generation with real Qdrant local/server filtering. They establish parser/chunker behavior, idempotency, metadata, token budgets, scope denial and citation rejection. They do not establish cloud-provider availability or answer quality. Live generation remains unverified until a configured provider is exercised with explicit opt-in.
