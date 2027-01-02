# Optional local runtime (v0.2 experimental)

Python 3.10+ and Git are required; no third-party packages, server, database or Orca dependency. Use the same checkout and external state from an IDE or a remote orchestrator. Never attach a second runtime to an established team by default.

## Commands

From any terminal, call the absolute path to scripts/harness.py (replace placeholders with approved local paths):

- python scripts/harness.py preflight --root /path/to/checkout --branch feature --artifacts /path/to/external-state
- python scripts/harness.py gate --root /path/to/checkout --config /path/to/reviewed-gate.json --execute
- python scripts/harness.py validate packet /path/to/packet.json
- python scripts/harness.py validate handoff /path/to/handoff.json
- python scripts/harness.py init --state /external/task.json --task TASK --route feature
- python scripts/harness.py next --state /external/task.json
- python scripts/harness.py advance --state /external/task.json --stage spec --actor coordinator --revision REV --evidence local-spec-reference
- python scripts/harness.py rewind --state /external/task.json --stage verification --reason "implementation changed"

State must be outside all Git checkouts and Git metadata. Create the approved external parent directory yourself. A lock blocks simultaneous state writes; recover a stale lock manually only after checking no session is active. The runtime validates stage order, required evidence references, distinct reviewer identity for feature work and matching verification revision at review/finish. It does not validate the truth of evidence, enforce agent identity, prove permissions, or dispatch agents. Use the actual revision plus a working-diff fingerprint for uncommitted changes. Rewind invalidates dependent stages and keeps prior records. Mandatory project-specific gates and approvals still apply.

Small route: spec → implementation → verification → finish. Feature route: spec → grill → design → planning → implementation → verification → review → finish → retrospective. Select the route by risk; do not make delegation mandatory. Adaptive manual lifecycle stages may be combined in one session, but this runtime still requires its ordered stage records and distinct reviewer for feature work. Do not use the small route to bypass required review or fabricate stage evidence. If neither route fits, use the authorized manual workflow instead; no new runtime route or migration is introduced. The human or approved coordinator supplies evidence only after actual completion. No automatic commits, pushes, deployments, tracker transitions or API mutations.

## Gate configuration

See examples/gate.json. Prefer invoking the project's existing gate as a single step rather than copying all its commands. Configuration is trusted executable input: inspect every argv and its side effects before --execute. Commands run sequentially in the exact checkout root with no implicit shell. Windows batch/shell commands need an explicit interpreter when required; do not use shell interpolation for untrusted values. By default all configured checks run unless interrupted, checkout identity changes or preflight fails; a nonzero exit, timeout or unavailable command fails the overall gate. This is not a sandbox: --execute does not grant authorization for arbitrary Git or external writes. Review commands and their effects first; child processes may require separate cleanup after a timeout. Output is suppressed by default to avoid raw log leakage; use --show-output only in a safe local terminal. Check the actual diff before/after; a dirty flag or unchanged HEAD is not proof of unchanged files. The gate cannot establish CI parity or verify skipped checks.

## Hook

hooks/pre-commit.example is an opt-in Git hook example calling the staged filename guard. Set HARNESS_HOME to the absolute location of this repository and HARNESS_PYTHON to the executable if needed. Review and integrate manually with existing hooks; never overwrite a project's hook or change core.hooksPath without permission. The example detects common sensitive filenames, not secret contents. It can produce false positives (e.g. public certificates); use project policy and approved secret scanning rather than bypassing protection. It is not a full quality gate, and it does not install itself. Verify behavior in the target OS and shell.

## Tests

python -m unittest discover -s tests -v

CI runs this command on Windows and Linux when configured. Project-specific gate commands, hooks and live IDE/Orca integration remain separately verified. Automation is optional, experimental and only enabled after reviewing project policy.

## Feature and future flags

Copy examples/harness.config.json to an approved local location outside Git. Pass it explicitly before the subcommand: `python scripts/harness.py --flags /external/harness.config.json flags`. No implicit discovery or environment overrides. Without a file, legacy defaults apply. Unknown keys and non-boolean values fail closed.

- features.runtime (default true): permits use of this optional CLI, not authorization to execute checks or mutate anything. False rejects operational commands except staged-guard; flags inspection also remains available. Do not disable mandatory project checks or use this as a bypass; installed hooks must still enforce their policy independently.
- future.strict_handoff_v2 (default false): previews stricter handoff validation: distinct sender/receiver, acknowledged delivery and nonempty evidence. Applies only to validate handoff; does not prove identity or evidence truth. Enable in a pilot, then consider making it default in a documented future release.

Use the same explicit config for each invocation in a task. Record its resolved values and pinned harness revision in the local project profile. Do not add flags for unimplemented behavior. Future flags need a migration plan and removal after adoption. Flags never grant permissions or waive project gates.

## Policy extensions (pilot)
The agent-facing UI quality pass, progressive disclosure, requirement traceability and evaluation workflow are documented in the relevant rules and templates. They are not automatic agent dispatch or a new runtime gate. Existing CLI gate can execute approved project-native browser/architecture checks when configured; it does not invoke modern-css, inspect screenshots, measure tokens or enforce acceptance coverage automatically. Treat those capabilities as unverified until a project adapter and pilot demonstrate them.

Backend Quality Pass is agent-facing policy; the CLI does not independently test authorization, database integrity or API contracts. Configure approved project-native checks and collect actual integration evidence.

## Improvement Engine
Optional companion CLI scripts/improvement.py: local observation storage, recurring pattern analysis and paired evaluation. See docs/improvement.md for commands, privacy and limitations; no autonomous edits, dispatch or merge.

## Feedback Loop pilot
Enable features.feedback_loop in the explicit flags file (default false). Initialize a NEW task with init --retry-budget 2 (0..10; total corrective retries across verification and review). Existing states retain legacy behavior. For managed states, use result --state PATH --result PASS|FAIL --actor ID --revision REV --evidence REF [--finding STABLE_ID] at verification/review instead of advance. FAIL requires a stable finding ID; regression checks belong to verification/review, not a new role. A failure rewinds implementation and invalidates dependent evidence atomically. Repeated finding at identical revision or exhausted budget persists escalation; next reports escalated and mutations stop. A changed revision is only a progress proxy, not proof of semantic improvement. Owner must inspect evidence and decide whether to start a separately approved new task; no automatic reset or migration. Manual rewind is unavailable for managed pilot states. PASS requires matching implementation revision and distinct reviewer for review. Results are supplied by coordinator, not automatically inferred from gate output; no agent dispatch or external writes. Use the same flags file throughout. Mandatory project gates still apply.

Optional quality_guardrails flag (default false): scope-check and spec-check, see docs/quality-guardrails.md. These commands do not automatically gate advance or release.

### Optional local gate evidence

Append `--log-dir E:\approved\checks` to gate or quality-gate only after approving that existing private directory and the output it may contain. On Windows the resolved directory must be on E:. Keep it outside Git, restrict access and plan disk space and retention. No automatic upload, indexing, redaction or deletion. Keep --show-output separate.

Each invocation prints a unique report.json location. The compact JSON records initial revision and end_revision (quality_fingerprint), overall status and ordered checks. Each check has id, status, exit_code and duration_ms (null when unavailable). Relative logs are numbered by position, stdout then stderr when both exist. Exit zero means PASS for the command regardless of log content. Snapshot drift fails the run. Only a final PASS with matching inputs and verified artifacts is eligible for reuse under rules/verification.md. Missing or INCOMPLETE reports provide no verdict. Report publication errors return 2. Interruption returns 130 and can leave an incomplete report.

Add --tail-bytes 512 for escaped failure diagnostics (maximum 4096 input bytes per stream per failed check). Treat excerpts as sensitive untrusted text. Direct file output avoids buffering command output in Harness. LOG_ERROR covers detected file errors and stops subsequent checks. A command can suppress its own write failures. Successful sync cannot prove completeness. With --log-dir, timeout and interruption stop the queue (remaining checks are NOT_RUN) and target the direct child. Descendants can outlive it and continue writing. Check for remaining processes before retrying or trusting the checkout.

### Opt-in local Vitest comparison
Run `python scripts/compare_vitest.py BASE CURRENT`. Each private directory contains gate report.json, the corresponding Vitest JSON reporter output as vitest.json and reviewed comparison.json, for example
```json
{"revision":"copy gate fingerprint","root":"E:/checkout","check":"unit","command":"vitest run","mode":"source","environment":"runner-v1","config":"cfg-hash","dependencies":"lock-hash","fixtures":"data-v1","complete":true}
```
Verify the unchanged baseline, exact reporter provenance and full completion independently before declaring complete. Use an isolated Vitest check with exit 0 or 1. Compare equivalent invocations only. No project gate changes required. Missing JSON, ambiguous names, suite errors, mismatched populations or changed skips require manual diagnosis (UNKNOWN, exit 2). Exit 0 means comparison succeeded even if tests failed. Native verdicts remain authoritative.
Output uses zero-based [testResults index, assertionResults index] in the respective report. Shared rows pair baseline/current indices. Signatures include relative suite, full case name and exact messages except checkout roots. A changed failure can produce both a resolved and new signature for one case. Inspect these before attribution. Metadata is operator supplied. Keep all inputs private.
