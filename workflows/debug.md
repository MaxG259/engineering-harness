# Debug workflow
1. Capture expected vs observed behavior and exact environment/revision.
2. Reproduce minimally; record actual browser/network/log/test evidence. Do not infer backend behavior from UI alone.
3. Isolate root cause across UI, state, API, runtime and configuration; distinguish unrelated baseline failures. Compare actual installed runtime against CI where relevant.
4. Propose minimal fix; escalate contract or architecture changes. Never alter business rules or weaken tests to hide failure.
5. Add regression test where practical and authorized; verify user-facing behavior and adjacent scenarios.
6. Record cause, evidence, fix, checks and remaining unknowns. Do not label unreproduced hypothesis as confirmed.
