# Harness evaluation and maintenance
Use after meaningful tasks or before promoting a new rule. Establish a baseline with pinned Harness revision, model/config, task type, checkout and acceptance criteria. Compare one change at a time on equivalent tasks or isolated approved fixtures, not production mutations. Repeat when practical; record confounders and variance. Measure actual tokens/cost if available, elapsed time, retries, human interventions, acceptance coverage, regression failures and independent review findings. Missing metrics are unknown, not zero. Never trade required security or quality for savings. Store anonymized summaries only; preserve raw artifacts locally.

Decision: keep as pilot, promote, revise, revert or defer based on evidence. Record owner, rationale and review trigger in decision log. At retrospectives inspect contradictory, duplicated, stale and unused rules/skills; consolidate or remove with review, preserving project-owned policies and migration notes. Do not automatically rewrite Harness based on a single agent report. No scheduled jobs, new dependencies or external writes implied.

## Sources for further research
- https://openai.com/index/harness-engineering/
- https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- https://github.com/obra/superpowers
- https://github.com/github/spec-kit
- https://github.com/mattpocock/skills
- https://github.com/garrytan/gstack
These are references for independent practices, not copied source or proof of effectiveness in this Harness.

Optional executable storage, recurrence detection and paired comparison: docs/improvement.md. Do not infer benefit from a candidate report or a green CLI test alone.

## Targeted replay after process changes
Use synthetic scenarios with explicit expected decisions: ambiguous UI reference or conflicting scope; approved API missing on DEV; unavailable worker access; legacy QA data with failing restoration; stale CI paired with a separate failing audit; shared UI consumer regression. Evaluate whether the agent requests only material missing evidence, keeps independent slices moving, preserves data, and attributes each verdict to the correct snapshot. Runtime unit tests establish CLI behavior; these replays assess agent decisions.

For routing experiments compare direct execution and a bounded handoff using the same fixture, acceptance and tool availability. Keep model/reasoning fixed when isolating routing cost; when comparing actual model choices, declare that as a separate experiment. Count input/output/cached tokens, elapsed time, retries and human interventions across all sessions, including coordination. Use the existing telemetry checkpoint and Improvement Engine paired comparison. Target a 20% median input reduction as a pilot threshold with no lost mandatory evidence or blocking regressions; defer claims when coverage is incomplete.
