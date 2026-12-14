# Backend quality pass
Mandatory for any change to server behavior, data, access or external integration. Coordinator selects relevant checks and installed stack-specific skills; inspect actual versions and primary docs. No mandatory new dependency, server or framework.

## Implementer self-check
- Contract: verify approved acceptance IDs, inputs, outputs, errors, nullability, pagination/sorting and compatibility; one owned contract, no invented fields. Reuse CMS/native API where sufficient.
- Architecture: preserve boundaries between transport, business rules and storage where useful; avoid speculative layers and duplicate logic. Check hosting/runtime compatibility before changing infrastructure.
- Security: server-side validation, authentication/authorization per operation and object, least privilege, public field projection, secrets kept server-side. Test anonymous, authorized and forbidden roles, cross-account isolation and draft/media exposure when applicable. CMS local APIs may bypass access controls by default; verify actual settings and generated endpoints.
- Data integrity: check constraints, missing/duplicate data, stable ordering, atomicity/concurrency, idempotency and migration/rollback where relevant. Do not write to shared or production data without approval.
- Reliability: distinguish invalid input, not found, forbidden, empty results and server failure; bounded retries/timeouts where applicable. External notification failure must follow approved persistence semantics; never fake success.
- Performance: inspect query count, unnecessary data fetching, unbounded lists, indexes and N+1 risks; measure before optimizing.
- Observability: useful sanitized errors/logs and correlation where supported; never log tokens or personal data.
- Verification: run approved type/lint/unit checks; use integration tests with isolated real storage and actual access identities for persistence/security claims; test boundaries and failure cases. Mock results are not real integration evidence. Read back writes where authorized. Record exact commands, revision/diff, environment, outcomes and local artifacts.
- Independent review for significant changes: requirements coverage, contract/security/data integrity, code quality; bounded correction loop. Mark unavailable checks NOT VERIFIED and escalate material blockers before acceptance.

For a fullstack slice, coordinator owns the contract and orders dependencies; frontend and backend workers do not overlap writable paths. Both passes apply. Verification checks actual end-to-end user behavior and API/storage evidence, not merely a green UI; no dedicated QA worker is required unless project policy or independent review requires one. Reuse valid evidence under rules/verification.md. No automatic dispatch or production writes.

## Security Quality Gate (CASE-001 pilot)
Apply to changes affecting public endpoints, identities, permissions, sensitive data or billable operations. Coordinator records applicability and rationale; unrelated tasks skip this gate.
- Spec/Grill: identify actors, resource permissions, abuse cases and cost exposure.
- Design/Planning: map trust boundaries and public/internal entry points; deny access by default unless explicitly public. Plan negative tests and resource limits proportional to risk.
- Implementation: enforce authentication and operation/object authorization at trusted server boundaries; UI visibility and middleware alone are insufficient. Validate input, verify actual framework exposure of internal functions, and bound billable operations with appropriate quotas/rate limits.
- Verification/Review: exercise direct API calls in authorized isolated environments with anonymous, forbidden, allowed and cross-tenant identities where relevant; verify rejected writes have no side effects and internal functions cannot be called publicly. Check abuse limits without incurring unauthorized costs. Record evidence using existing verification rules; mocks alone do not prove deployed security.
- Finish: unresolved critical security findings block completion; missing material evidence is NOT VERIFIED, not PASS. Escalate to owner.
- Retrospective: record evidence, false positives and cost of checks; propose reviewed improvements through the existing Improvement Engine. CASE-001 is a hypothesis derived from an unverified external case, not a confirmed incident.
This is agent-facing policy, not an executable security scanner. Use project-native tests and avoid mandatory new tooling.
