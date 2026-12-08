# Security implementation and remaining work

## Current controls

- Argon2id password hashing; password length validation; generic login errors; canonical UPPERCASE email storage and lookups, with display names/passwords preserved.
- Signed, short-lived access JWTs with issuer/audience/type/required-claim checks. UUID user and session-family IDs come from verified claims; active user/session state is checked server-side.
- Random refresh tokens are stored only as SHA-256 hashes. Row locks serialize rotation of the same token. Reuse commits family revocation before returning an error. Logout revokes the family; password changes revoke all user sessions.
- HTTP-only, SameSite=Strict cookies; Secure and `__Host-` names in production. All unsafe API requests require an allowlisted Origin and a signed expiring CSRF proof bound to the refresh cookie. Fetch a new proof after rotation.
- Atomic Redis authentication attempt limits by hashed remote address and identity. Authentication fails closed if its limiter is unavailable. Reverse-proxy client-IP trust and deployment-specific limits require production configuration.
- Resource ownership is enforced in repository predicates for reads/list totals/updates/deletes. Pydantic rejects unknown mutation fields, role escalation, ownership changes and invalid input. Separate services preserve query ownership.
- Explicit CORS origins, server-generated request IDs, sanitized errors and structured logs that exclude request bodies/query strings/tokens/private content.
- RAG ownership/version/readiness filters, configuration-specific embedding indexes, backend-generated source IDs, private MinIO bucket initialization and no privileged LLM tools.

## Limits

This is a local development foundation. Production configuration intentionally requires strong signing secrets, HTTPS origins and MinIO TLS; the provided Compose stack uses local HTTP and is not a production deployment recipe. MinIO currently uses local root credentials for bootstrap/health; a least-privilege application account and TLS need deployment work.

Document upload/preview authorization, parser process isolation, durable ingestion/cleanup, complete admin authorization, password-reset delivery, broader abuse/AI usage quotas, audit persistence and production security headers remain unfinished. Authentication is implemented in the API; a protected application UI is still planned. Do not expose the development stack publicly as a completed product.

The MinIO upstream repository is archived, and its release availability/maintenance requires a production storage decision. The local image builds the official tagged security release instead of trusting a third-party binary mirror. See [deployment notes](DEPLOYMENT.md).

Deterministic PostgreSQL tests verify ownership and rollback. Refresh replay tests verify committed revocation. These serial tests do not establish correctness under all concurrent request/worker failures. Citation membership checks do not prove every generated statement is entailed by a source or guarantee resistance to every prompt injection.

Only synthetic/permitted documents belong in examples. Keep `.env`, keys, uploaded documents and runtime databases out of Git. Live provider tests remain opt-in; no application fallback generates fake AI answers or analytics.
