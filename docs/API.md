# Implemented HTTP API

Interactive reference: `http://localhost:8000/docs`. Machine-readable export: `docs/openapi.json`. Application routes use `/api/v1`; `/health` is process liveness and `/ready` checks PostgreSQL, Redis, Qdrant and the private MinIO bucket. Readiness does not replace migration checks or prove any AI provider is configured.

| Method | Path | Current behavior |
| --- | --- | --- |
| GET | `/api/v1/auth/csrf` | Issue a signed CSRF proof bound to the current refresh cookie, or to the pre-login state |
| POST | `/api/v1/auth/register` | Create USER account and session; set HTTP-only cookies |
| POST | `/api/v1/auth/login` | Verify credentials; create session |
| POST | `/api/v1/auth/refresh` | Rotate refresh token; replay revokes the family |
| POST | `/api/v1/auth/logout` | Revoke current family and clear cookies |
| GET | `/api/v1/auth/me` | Return current active user from verified session |
| POST | `/api/v1/auth/change-password` | Verify current password, change hash, revoke all sessions |
| POST | `/api/v1/knowledge-bases` | Create a knowledge base owned by the authenticated user |
| GET | `/api/v1/knowledge-bases` | Owner-scoped listing, literal substring search, `page` and `limit` |
| GET/PATCH/DELETE | `/api/v1/knowledge-bases/{resource_id}` | Read/update/delete only an owned knowledge base |

Every state-changing request needs a permitted `Origin` and `X-CSRF-Token`, plus the CSRF cookie set by the challenge endpoint. Fetch the challenge again after login/registration/refresh changes the session cookie. Browser clients send `credentials: "include"`. Authentication access/refresh tokens never appear in JSON bodies or JavaScript storage. CSRF proofs are intentionally readable from the challenge response; the proof alone does not authenticate a user.

For local PowerShell inspection:

```powershell
$challenge = Invoke-RestMethod http://localhost:8000/api/v1/auth/csrf -SessionVariable kbSession
$headers = @{ Origin = 'http://localhost:3000'; 'X-CSRF-Token' = $challenge.data.csrf_token }
# Use -WebSession $kbSession and -Headers $headers on a POST/PATCH/DELETE.
# Body schemas and constraints are documented in /docs.
```

Create bodies accept `name` (1–120 meaningful characters), `description` (up to 2000 characters), and a six-digit hex `color`. PATCH rejects unknown properties, explicit nulls and empty updates. Owner IDs/roles/internal fields are never editable. Lists accept integer `page` 1–100000 and `limit` 1–100; wildcard characters in `search` are escaped as literal text. Cross-user and absent resources return the same 404 contract.

Normal responses contain `success`, `message`, and `data`. Error envelopes contain `success: false` and `error: {code, message, request_id}`. `X-Request-ID` is server-generated; validation responses do not echo credentials/private input. File/SSE/health responses may use native formats when implemented.

Password reset, document, conversation, message streaming, feedback, analytics, evaluation and administration routes from the full specification are **not implemented yet**. Do not use the specification's target endpoint list as evidence that those routes exist.
