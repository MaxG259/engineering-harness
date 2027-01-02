# Code review

Start with [verification](rules/verification.md) for scope, evidence, findings and verdicts. For significant changes, follow [independent review](workflows/lifecycle.md) in order: acceptance coverage, then implementation quality.

Use the diff to select only relevant rows. Skip unchanged guidance already in context.

| Change or risk | Source of truth |
| --- | --- |
| Logic, state transitions, reuse, layer boundaries | [Coding](rules/coding.md) |
| Data volume, lookup, rendering or request frequency | [Algorithms A1–A11](rules/algorithms.md) |
| Components, layout, interaction, accessibility | [Frontend and visual checks](rules/frontend.md) |
| API contracts, DTOs, mocks | [Integration M1–M10](rules/integration.md) |
| Server, storage, permissions, fullstack behavior | [Backend and security](rules/backend.md) |
| Public pages, indexing, rendering | [SEO](rules/seo.md) |
| Agent permissions, isolation, baseline | [Agent safety](rules/agent-safety.md) |
| Deployment, secrets, recovery | [Operations](rules/operations.md) |
| Worktrees, merge, release | [Git](rules/git.md) |
| Agent context and token use | [Efficiency](rules/efficiency.md) |

Reuse [acceptance evidence](templates/evidence.md). For enabled pilots only, see [quality gates](docs/factory-quality.md) or [feedback loop](docs/runtime.md).
