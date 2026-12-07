# Lifecycle and orchestration
Choose risk-based route: small fix = reproduce/implement/verify; research = evidence/report/decision; feature = full lifecycle below. Mandatory project gates always apply.
1. Spec: preserve original requirements, acceptance criteria and non-goals.
2. Grill: reconcile contradictions, risks, unknowns; escalate decisions.
3. Design: boundaries, contracts, alternatives and selected approach.
4. Planning: dependency-ordered small task packets, owners, allowed paths and checks.
5. Implementation: dispatch only current packet; no concurrent edits to overlapping files. Use native orchestrator capabilities if available and verified; no invented CLI. Prefer direct work for trivial tasks; strong model for ambiguity, economical worker for bounded tasks.
6. Verification: collect actual command/browser evidence.
7. Review: independent review for significant changes; bounded fix/recheck loop; escalate repeated failure.
8. Finish: acceptance, authorized Git/release actions, archive concise decisions, clear active state only after completion.
9. Retrospective: record observed failure, cause, proposed improvement and measurable success criterion; promote rules after evidence and review.
Coordinator owns state and shared contracts. Worker acknowledges receipt; dispatch is not delivery. On interruption record handoff; resume from actual diff and state. No automatic external actions. Track elapsed time, retries, checks and token usage only if available.

Use project-native checks and roles rather than recreating them. Choose direct IDE execution for cohesive changes; use orchestration for independent tasks or genuinely independent review when its overhead is justified. Human checkpoints are for material unresolved decisions, policy/permission changes and dependent blockers, not routine steps already authorized. Set a bounded review budget by risk, track unresolved findings and escalate at the limit. Validate handoff structure separately from evidence and acknowledgement.
