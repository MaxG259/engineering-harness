# Local setup (manual pilot)
Clone this repository beside the product repositories; pin a reviewed commit or tag for each project. Do not automatically pull during active tasks.
In each product create a local .harness directory (or keep it outside the repository if policy requires). Use .git/info/exclude for untracked local files if permitted; this does not protect tracked files or secrets. Verify with git check-ignore. Never bypass employer policy.
Configure the agent's actual entry instructions to point explicitly to this repository's AGENTS.md and the local project profile. A nested AGENTS.md is not guaranteed to load automatically.
Local profile: project root, authoritative team docs, architecture/stack, allowed tools, Git permissions, exact check commands, environment restrictions, escalation contacts (local only). Keep spec/state/handoffs and history locally. Migrate old RULES selectively; retain original project-specific rules until verified. Move stable architecture/decisions out of history; archive completed tasks concisely.
Orca is the current pilot adapter, not a dependency of the universal rules. No scripts, hooks, automatic dispatch or runtime are implemented yet. Test the instructions on a real task before adopting them elsewhere.

Use templates/project-profile.md to capture local policy; templates/decision.md for accepted or superseded decisions. See docs/audit.md for migration scope and limitations. Keep old source rules until their project-specific content has been checked and retained.
