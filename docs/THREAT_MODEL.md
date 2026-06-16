# Threat Model

## Scope

System components:

- Public frontend.
- FastAPI backend.
- Worker process.
- Postgres.
- OpenRouter model provider.
- Admin/review endpoints.

High-risk domains:

- Visa guidance.
- Payment guidance.
- Internet/VPN/app guidance.
- User feedback containing PII.

## Threats and Mitigations

| Threat | Current Mitigation | Residual Risk |
| --- | --- | --- |
| Prompt injection in model/tool outputs | Keyword and phrase detection, schema validation, human-review fallback | Pattern matching can be bypassed with paraphrase, unicode tricks, or multilingual attacks. Needs larger adversarial set and model-based classifier. |
| Source hallucination | Source allowlist validation and URL/domain filtering | Domain allow by netloc may still need tighter exact URL policy for high-risk sources. |
| Visa/payment overclaim | Forbidden certainty claim detector and human review flags | Semantic equivalents can bypass keyword checks. |
| PII in feedback | Regex redaction before audit | Regex can miss unusual formats or image/file PII. No ML/NER redactor yet. |
| Admin endpoint abuse | Admin token required | No token rotation automation, no per-admin identity, no audit by admin actor. |
| Rate-limit bypass | Per-client rate limit based on client IP/proxy config | Multi-replica deployments need shared/edge rate limiting. IP-based limits can be bypassed. |
| Share token leakage | Random token, hashed at rest, expiry, revoke endpoint | Hash is unsalted SHA-256. Token entropy is high, but HMAC/pepper would be stronger. |
| Worker job duplication | Postgres `FOR UPDATE SKIP LOCKED` claim | Long-running jobs can still need idempotent pack generation and automatic retry policy. |
| Provider outage | Retry, fallback models, circuit breaker | User-facing fallback behavior should be explicit in UX and product copy. |
| Cost runaway | Per-call cap and monthly budget ledger | In-memory ledger does not survive restart or multi-replica deployments. Needs DB-backed ledger. |

## Production Requirements Before Public Launch

- Move rate limiting to edge or shared store.
- Replace admin token list with managed secrets and rotation policy.
- Use HMAC/peppered hash for share tokens.
- Expand red-team eval set and run it in CI.
- Store AI budget ledger in Postgres.
- Add distributed tracing and alerting.
- Add data retention policy for audit logs and metrics.
