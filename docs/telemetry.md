# Telemetry v1 — opt-in pilot
Python standard library; no hooks, network, scheduler or LLM calls. Use a fresh approved external SQLite and separate task-level Improvement Engine store on E: on Windows. Do not import or sum historical pilot stores. Keep old databases read-only; replay only verified bindings into the new database. No automatic migration.
Commands: python scripts/telemetry.py --db E:/telemetry/v1.sqlite COMMAND
- start --run RUN --project PROJECT --task TASK --cohort COHORT --root HARNESS_CHECKOUT (clean Git HEAD captured)
- stage --run RUN --phase implementation
- bind --run RUN --session SESSION --turn TURN --agent AGENT --model MODEL
- scan --path ROLLOUT --session SESSION
- report --run RUN
- verify --run RUN --root HARNESS_CHECKOUT --inventory INVENTORY
- finish --run RUN --root HARNESS_CHECKOUT --inventory INVENTORY
- export --run RUN --store E:/telemetry/task-observations.json [--retrospective EXTERNAL_JSON]
Use opaque identifiers. Register every turn explicitly, including delegated sessions, before closing. Model in binding is expected model; actual model comes from usage. Stage is a coordinator label, not a workflow transition gate. Full prefix hashing detects modifications but rereads prefix bytes; only new events are parsed. SQLite serializes writers. Invalid usage blocks scan; investigate locally. No prompts stored. Only tested Codex event schema supported. Completion without session is attributed to the explicitly selected rollout session. Do not use shared/mixed-session rollouts.
The old finish command now requires both extra arguments. Finish repeats verification inside the closing transaction. Failure leaves the run open and blocks export. Earlier closed runs have no verification guarantee. Keep them read-only. Coverage depends on the independent inventory. A turn missing from both sources is undetectable. Quality defaults to unknown. Use pre-agreed comparable cohorts for evaluations. Separate task-level store from old turn-level exports. No live Orca validation yet.

## Runtime verification and compatibility
When a usage event omits its model, keep the measured counters under UNKNOWN. Summary coverage remains UNKNOWN and verification blocks finish even if the binding also says UNKNOWN. A requested model in turn context cannot establish which model served a response.

Before finish, coordinator builds an independent inventory from actual native session/turn history, including every Worker: external JSON array of objects with session, turn, agent. Do not derive it from telemetry bindings. Run verify --run RUN --root HARNESS_CHECKOUT --inventory INVENTORY. Nonzero exit means not ready for review. A matching inventory and clean pinned checkout are necessary, not proof of actual loaded instructions or live activation. Confirm those separately in Orca. Expected model labels must match observed model IDs or be investigated.
For a new Codex release, capture a sanitized actual rollout fixture locally, compare known per-response totals with report, replay twice, check partial lines and completion. Synthetic interleaving tests only establish tolerance of unrelated event types, not compatibility with a specific release. Do not ingest exec --json events as rollout usage without verified schema.
At Retrospective, before first export, optionally supply --retrospective EXTERNAL_JSON with metrics (only non-token METRICS keys), quality (all QUALITY keys), patterns (existing taxonomy). Coordinator derives this from actual CONTEXT.md evidence, reviews and sanitizes it. Unknowns remain null. Export combines measured tokens and retrospective in one immutable observation. Do not export twice with different content or rewrite historical observations. Run Improvement Engine analyze afterward.

## Coordinator checkpoint for measured runs
Before measuring a task, use an approved external test store and clean pinned checkout. On each intended runner, verify one representative completed turn with start, bind, scan and report. Record which runners and export formats are supported. Keep an expected session/turn list in local task state. At the next checkpoint scan the previous completed turns; active turns stay pending. Before finish, reconcile the expected list with observed records (including delegated sessions). For unbound, unsupported or incomplete coverage, record UNKNOWN with reason and withhold the run from comparable export. Do the same if the active Harness revision or cleanliness cannot be verified. Synthetic smoke proves the collector path only, not live provider integration or token savings.

Use summary --run RUN with the existing --db option. Groups are ordered by uncached input. Cached input is a subset of input. UNKNOWN means incomplete bound coverage, BOUND_ONLY still needs expected-turn reconciliation. Neither implies monetary cost. Preserve report and export semantics.
