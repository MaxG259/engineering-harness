# Core
- Confirm repository root, branch, existing changes, task source and scope. Preserve unrelated work.
- Read current team requirements; approved project rules take precedence over generic defaults. Escalate conflicts, missing contracts, new dependencies, scope or architecture changes.
- Use the simplest sufficient solution; reuse existing patterns. Research nontrivial decisions using primary documentation and record evidence.
- Agree on plan and permissions before mutations; within approved scope avoid repeated confirmations. Never infer permission for Git, external writes, deployment or production data.
- Search narrowly; read relevant ranges, avoid generated output and full archives. Parallelize only independent work. Prefer deterministic tools over LLM checks.
- No secrets, customer data, private URLs or raw project logs in shared harness. Follow employer disclosure policy; never misrepresent authorship.
- Report facts, assumptions, blockers and next action separately. Explain important decisions plainly.

## Windows execution and storage (mandatory)
On Windows, task execution is E:-only. Start task processes from an E:-resident checkout or task directory, and keep all task-writable state on E:, including working directories, temporary files, caches, browser profiles, logs, screenshots and runtime/session databases. Set `TEMP`/`TMP` and tool-specific cache, profile and state paths to E: before launch; verify the resolved paths and available space first. If E: is unavailable or unwritable, or any task/session state cannot be redirected to E:, stop before launch and report the blocker. Never fall back to another drive. Read-only executables installed elsewhere may be used when all writable runtime state stays on E:.

## Project-first adoption and permissions
For an established project, reuse its instructions, skills, reviewers and executable gates. Add only missing coordination or evidence mechanisms; do not install a second harness by default. Direct IDE work is a valid execution mode. Resolve conflicting sources with the responsible owner; an accepted decision does not prove deployment or implementation. Record the applicable revision and unresolved conflict.
Each permission states action, target, scope and lifetime (current task, iteration or explicit expiry). Pass it to the executor; do not infer broader permission from a previous action. User approval cannot override non-waivable project or security policy. Escalate ambiguity only for the affected action; continue independent authorized work.

## Private Harness maintenance
Keep personal experiments, prompts, metrics and review artifacts outside team checkouts and services. Use isolated local fixtures and private review. Do not involve colleagues, file team tickets, change shared configuration or trigger team CI for personal Harness work.
