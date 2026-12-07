# Algorithm review
Before choosing an algorithm ask: input size/bounds, invocation frequency, and where computation belongs (client/server/database). Small bounded inputs may justify simple scans. Measure before optimizing.
| ID | Situation | Candidate |
|---|---|---|
| A1 | repeated lookup | Map/index rather than nested scans |
| A2 | membership/deduplication | Set |
| A3 | search input | debounce and cancel/ignore stale responses |
| A4 | high-frequency events | throttle or requestAnimationFrame |
| A5 | derived data | compute from source, avoid duplicate state |
| A6 | large rendered lists | pagination/virtualization if warranted |
| A7 | large dataset filtering | server-side filtering where supported |
| A8 | independent requests | parallel; choose failure semantics deliberately |
| A9 | trees | traversal with appropriate depth limits |
| A10 | expensive computation | profile, then cache/move if justified |
| A11 | grouping | single-pass aggregation where useful |
Review applicable IDs with PASS/WARN/FAIL/NOT VERIFIED, file:line, evidence and minimal fix. No rigid numeric thresholds or automatic refactors.
