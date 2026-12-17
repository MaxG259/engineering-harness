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

## Runtime verification and compatibility
Before finish, coordinator builds an independent inventory from actual native session/turn history, including every Worker: external JSON array of objects with session, turn, agent. Do not derive it from telemetry bindings. Run verify --run RUN --root HARNESS_CHECKOUT --inventory INVENTORY. Nonzero exit means not ready for review. A matching inventory and clean pinned checkout are necessary, not proof of actual loaded instructions or live activation. Confirm those separately in Orca. Expected model labels must match observed model IDs or be investigated.
For a new Codex release, capture a sanitized actual rollout fixture locally, compare known per-response totals with report, replay twice, check partial lines and completion. Synthetic interleaving tests only establish tolerance of unrelated event types, not compatibility with a specific release. Do not ingest exec --json events as rollout usage without verified schema.
At Retrospective, before first export, optionally supply --retrospective EXTERNAL_JSON with metrics (only non-token METRICS keys), quality (all QUALITY keys), patterns (existing taxonomy). Coordinator derives this from actual CONTEXT.md evidence, reviews and sanitizes it. Unknowns remain null. Export combines measured tokens and retrospective in one immutable observation. Do not export twice with different content or rewrite historical observations. Run Improvement Engine analyze afterward.
