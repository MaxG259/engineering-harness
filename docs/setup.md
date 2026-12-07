# Local setup (manual pilot)
Clone this repository beside the product repositories; pin a reviewed commit or tag for each project. Do not automatically pull during active tasks.
In each product create a local .harness directory (or keep it outside the repository if policy requires). Use .git/info/exclude for untracked local files if permitted; this does not protect tracked files or secrets. Verify with git check-ignore. Never bypass employer policy.
Configure the agent's actual entry instructions to point explicitly to this repository's AGENTS.md and the local project profile. A nested AGENTS.md is not guaranteed to load automatically.
Local profile: project root, authoritative team docs, architecture/stack, allowed tools, Git permissions, exact check commands, environment restrictions, escalation contacts (local only). Keep spec/state/handoffs and history locally. Migrate old RULES selectively; retain original project-specific rules until verified. Move stable architecture/decisions out of history; archive completed tasks concisely.
Orca is the current pilot adapter, not a dependency of the universal rules. An optional local CLI and example hook now exist; no automatic dispatch or hook installation. See docs/runtime.md. Test the instructions on a real task before adopting them elsewhere.

Use templates/project-profile.md to capture local policy; templates/decision.md for accepted or superseded decisions. See docs/audit.md for migration scope and limitations. Keep old source rules until their project-specific content has been checked and retained.

## Established projects: thin adoption
First inventory project-owned rules, skills, agents, gates, CI and context conventions. Prefer a small local profile and references to team mechanisms over installing duplicate roles/workflows. A direct IDE agent can use the same risk-based lifecycle; an external orchestrator is optional for genuinely independent work. Check the intended working root and local artifact destination, including linked worktrees and symlinks, with permitted read-only checks. Do not relocate or delete existing material until preservation and policy are verified. Resolve conflicting UI/design or Git policies with the project owner. Pin sources where feasible; verify actual runtime support before enabling any optional automation.

## Shared IDE / remote sessions
Use one approved checkout and one external active context plus decision/history file. Stop the previous writer before switching; save current branch, revision, dirty paths, checks, blockers and next action. Reconcile with actual Git state before resuming. Keep project context and backups out of the universal repository. An external orchestrator is an access/coordination option, not another source of truth.
