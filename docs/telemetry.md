# Telemetry v1 — opt-in pilot
Python standard library; no hooks, network, scheduler or LLM calls. Use a fresh approved external SQLite and separate task-level Improvement Engine store on E: on Windows. Do not import or sum historical pilot stores. Keep old databases read-only; replay only verified bindings into the new database. No automatic migration.
Commands: python scripts/telemetry.py --db E:/telemetry/v1.sqlite COMMAND
- start --run RUN --project PROJECT --task TASK --cohort COHORT --root HARNESS_CHECKOUT (clean Git HEAD captured)
- stage --run RUN --phase implementation
- bind --run RUN --session SESSION --turn TURN --agent AGENT --model MODEL
- scan --path ROLLOUT --session SESSION
- report --run RUN
- finish --run RUN
- export --run RUN --store E:/telemetry/task-observations.json
Use opaque identifiers. Register every turn explicitly, including delegated sessions, before closing. Model in binding is expected model; actual model comes from usage. Stage is a coordinator label, not a workflow transition gate. Full prefix hashing detects modifications but rereads prefix bytes; only new events are parsed. SQLite serializes writers. Invalid usage blocks scan; investigate locally. No prompts stored. Only tested Codex event schema supported. Completion without session is attributed to the explicitly selected rollout session. Do not use shared/mixed-session rollouts.
Finish checks registered turns only; owner must confirm coverage and unchanged pinned Harness before export. Missing unregistered turns cannot be detected automatically. Task observations aggregate all bound completed turns, with unknown quality; not evidence of savings. Use pre-agreed comparable cohorts for evaluations. Separate task-level store from old turn-level exports. No live Orca validation yet. 

## Coordinator checkpoint for measured runs
Before measuring a task, use an approved external test store and clean pinned checkout. On each intended runner, verify one representative completed turn with start, bind, scan and report. Record which runners and export formats are supported. Keep an expected session/turn list in local task state. At the next checkpoint scan the previous completed turns; active turns stay pending. Before finish, reconcile the expected list with observed records (including delegated sessions). For unbound, unsupported or incomplete coverage, record UNKNOWN with reason and withhold the run from comparable export. Do the same if the active Harness revision or cleanliness cannot be verified. Synthetic smoke proves the collector path only, not live provider integration or token savings.

Use summary --run RUN with the existing --db option. Groups are ordered by uncached input. Cached input is a subset of input. UNKNOWN means incomplete bound coverage, BOUND_ONLY still needs expected-turn reconciliation. Neither implies monetary cost. Preserve report and export semantics.
