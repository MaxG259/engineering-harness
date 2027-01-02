# Engineering Harness — entry point
Status: v0.2 pilot; optional local runtime, no automatic agent dispatch.
Read project-owned instructions and permissions first. Then rules/core.md and the current task/state. Never override project policy or security restrictions. Resolve conflicts with the owner before acting.
Load only relevant modules:
- implementation: rules/coding.md; UI: rules/frontend.md; algorithms: rules/algorithms.md
- API or mocks: rules/integration.md
- verification: rules/verification.md; code review: [REVIEW.md](REVIEW.md)
- Git/release: rules/git.md
- orchestration: workflows/lifecycle.md and templates/task-packet.md
- SEO/public rendering: rules/seo.md
- hosting, security and delivery: rules/operations.md
- context/tool efficiency: rules/efficiency.md
- debugging: workflows/debug.md; UI-led API design: workflows/api-contract.md
- setup: docs/setup.md and templates/project-profile.md
Default to direct execution; use workflows/lifecycle.md for risk-based routing and justified delegation. Do not load archived history or all modules by default. Keep project context local. Changes to this harness require review; observations are not automatically mandatory rules.

- optional executable checks/state: docs/runtime.md (load only when requested and allowed)

For every visual UI change, automatically select the UI quality workflow in rules/frontend.md before implementation; reuse the loaded guidance at handoff unless it changed or context was lost; load the installed modern-css skill when applicable. Read rules/verification.md for evidence and templates/evidence.md. For retrospectives and experiments load workflows/harness-evals.md. Do not treat a skill as installed or executed without checking.

For backend/data/access/integration changes load rules/backend.md and applicable integration/operations rules before implementation; reuse unchanged guidance at handoff. Fullstack changes require both applicable quality passes and actual integration evidence; independent review remains required for significant changes. Follow rules/verification.md for evidence reuse.

At Retrospective, if the optional Improvement Engine is configured and authorized, follow docs/improvement.md: record actual sanitized observations, analyze recurring issues and propose bounded experiments. No autonomous core edits or merge.

Before implementation, apply rules/agent-safety.md proportionally to risk: scope, baseline, isolation and actual permissions. Recheck acceptance and owner approval before merge. Load incident-response references only when needed.

For explicitly enabled feedback_loop pilot, use docs/runtime.md managed result commands for verification/review. Do not create mandatory specialist agents or bypass escalation.

Deterministic First, AI When Necessary: prefer native executable checks and compact evidence; for approved quality_guardrails pilot load docs/quality-guardrails.md. Reuse independent reviewer for spec coverage.

For enabled quality_guardrails load docs/factory-quality.md at Planning/Verification/Finish; use project-native regression/release checks and optional measured performance budgets.

At handoff, compaction, suspected context loss or session change, apply the resume check in rules/efficiency.md with templates/state.md. For UI acceptance use the correction loop in rules/frontend.md before declaring completion.
