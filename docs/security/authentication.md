# Authentication & Session Security

## Password Storage

- Passwords are hashed exclusively with **Argon2id** (`argon2-cffi`, `time_cost=3`, `memory_cost=65536`, `parallelism=4`).
- Plaintext passwords are never persisted or logged.
- Email addresses are normalized (`strip().lower()`) before persistence and lookup to prevent case-variant duplicate accounts.
- Passwords require at least 10 characters (max 128) with uppercase, lowercase, and numeric characters.
- Transparent rehashing (`password_needs_rehash`) upgrades stored hashes on successful login if cost parameters increase.

## Token & Cookie Architecture

Browser authentication uses `HttpOnly` cookies exclusively (never `localStorage` or `sessionStorage`):

| Cookie | Purpose | Flags | Path |
|---|---|---|---|
| `finpilot_access_token` | Short-lived signed JWT (`HS256`, 15 min default) | `HttpOnly`, `SameSite=Lax`, `Secure` (env) | `/` |
| `finpilot_refresh_token` | High-entropy opaque refresh token (`secrets.token_urlsafe(48)`) | `HttpOnly`, `SameSite=Lax`, `Secure` (env) | `/api/v1/auth` |
| `finpilot_csrf_token` | Double-submit CSRF token | `SameSite=Lax`, `Secure` (env) | `/` |

### JWT Claims Validation
Access tokens include and strictly verify:
- `sub`: User UUID
- `sid`: Persistent `UserSession` UUID
- `iss`: `JWT_ISSUER` (`finpilot`)
- `aud`: `JWT_AUDIENCE` (`finpilot-api`)
- `jti`: Unique token UUID
- `iat`, `exp`: Issued-at and expiration timestamps

## Session Lifecycle & Revocation

- Every login and registration creates a `user_sessions` row storing an **HMAC-SHA256 digest** (`TOKEN_HASH_SECRET`) of the refresh token—never the raw refresh token.
- Every protected request verifies that the backing `UserSession` exists, `revoked_at IS NULL`, `expires_at > now()`, and `User.status == "active"`.
- `POST /api/v1/auth/refresh` rotates the refresh token in place and issues a fresh access JWT and CSRF token.
- `POST /api/v1/auth/logout` revokes the active session immediately and clears auth cookies.
- `POST /api/v1/auth/change-password` verifies the current password, updates the Argon2id hash, revokes **all** active sessions for the user across devices, and clears auth cookies.
- Disabled accounts (`status = "disabled"`) are rejected on login, token refresh, and protected endpoints.

## CSRF Protection

State-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) authenticated via cookies must include `X-CSRF-Token` matching the `finpilot_csrf_token` cookie (verified via constant-time `hmac.compare_digest`). Failure raises `403 csrf_validation_failed` and logs an `auth.csrf.failed` audit event.

## Rate Limiting

Authentication endpoints (`/register`, `/login`, `/refresh`, `/change-password`) enforce fixed-window rate limiting (`AUTH_RATE_LIMIT_MAX_ATTEMPTS`, `AUTH_RATE_LIMIT_WINDOW_SECONDS`) backed by Redis (`finpilot:ratelimit:auth:{scope}:{client_ip}`), with a bounded in-memory fallback if Redis is temporarily unreachable. Exceeding the limit returns `429 rate_limit_exceeded`.

## Known External Integration Gaps

- **Email Verification & Password Reset Delivery**: `users.email_verified` defaults to `false`. An SMTP/transactional email provider (SES, SendGrid, Postmark, etc.) is not configured in Phase 2, so outbound verification links and password-reset token emails are not sent. Do not treat `email_verified=false` as verified until an email delivery integration is wired in a future phase.
