<div align="center">

# Engineering Harness

**A project-first framework for AI-assisted software engineering.**

Clear specifications. Controlled execution. Verifiable outcomes. Continuous improvement.

[Getting started](docs/setup.md) · [Workflow](workflows/lifecycle.md) · [Runtime](docs/runtime.md) · [Evaluation](workflows/harness-evals.md)

</div>

---

## Overview

Engineering Harness provides a lightweight set of engineering practices, workflows, templates and optional local tools for working with AI coding agents.

The goal is not to automate every decision, but to make agent-assisted development predictable, traceable and accountable — from product requirements to verified delivery.

It is designed to complement existing project conventions, development tools and CI/CD pipelines rather than replace them.

## The engineering loop

```text
Specify → Design → Plan → Implement → Verify → Review → Deliver
   ↑                                                        ↓
   └────────────── Learn ← Retrospective ←───────────────────┘
```

Choose the lightest workflow that fits the task. Small fixes can be handled directly; complex changes benefit from deeper specification, independent review and coordinated execution.

| Principle | Practice |
| :--- | :--- |
| Specification first | Explicit requirements, acceptance criteria and scope |
| Context by design | Progressive disclosure and focused task packets |
| Intentional delegation | Risk-based orchestration, clear ownership and acknowledged handoffs |
| Deterministic first | Native checks, quality gates and evidence-based verification |
| Human accountability | Explicit permissions, review and controlled delivery |
| Continuous improvement | Retrospectives, measured experiments and reviewed changes |

## Repository

| Module | Purpose |
| :--- | :--- |
| [`AGENTS.md`](AGENTS.md) | Entry point for AI agents |
| [`rules/`](rules/) | Engineering, architecture, safety and quality guidelines |
| [`workflows/`](workflows/) | Development lifecycle, debugging and evaluation |
| [`templates/`](templates/) | Specifications, task packets, handoffs and evidence |
| [`scripts/`](scripts/) | Optional local runtime and improvement tooling |
| [`examples/`](examples/) | Example configurations and structured inputs |
| [`tests/`](tests/) | Runtime and tooling tests |

## Getting started

```bash
git clone https://github.com/MaxG259/engineering-harness.git
```

1. Read the [setup guide](docs/setup.md) and pin a reviewed revision.
2. Create a local [project profile](templates/project-profile.md) with your project's policies, stack and verification commands.
3. Point your agent's instructions to [`AGENTS.md`](AGENTS.md) and the project profile.
4. Apply the relevant workflow and rules to a real task; adapt based on evidence.

Existing project rules, skills, reviewers and quality gates take precedence. Keep project-specific context and sensitive artifacts local. Direct IDE work is supported; external orchestration is optional.

## Optional runtime

The experimental runtime requires Python 3.10+ and Git, with no third-party Python dependencies.

- Checkout preflight, reviewed quality gates and scope checks.
- Structured task packet and handoff validation.
- Local lifecycle state, evidence coverage and optional feedback-loop tooling.
- Retrospective analytics, recurring-pattern detection and paired evaluations.

```bash
python -m unittest discover -s tests -v
```

See the [runtime reference](docs/runtime.md), [quality guardrails](docs/quality-guardrails.md) and [Improvement Engine](docs/improvement.md) for configuration and limitations.

## Project status

**Active experimental pilot.** The practices and tooling evolve through real engineering tasks, reviewed retrospectives and bounded experiments. The runtime is opt-in; it does not automatically dispatch agents, enforce permissions as a sandbox, or merge and deploy changes.

[Current context](docs/context.md) · [Decision log](docs/decision-log.md) · [Evaluation workflow](workflows/harness-evals.md)

## Publication & license

Only sanitized engineering practices and reviewed examples belong in this repository. Private project context, credentials, customer data and raw execution logs must remain outside it.

The repository is publicly visible; a reuse license has not yet been selected.

---

<div align="center">

Built around a simple idea: **engineering discipline over agent autonomy.**

</div>
