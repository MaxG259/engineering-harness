# Local acceptance evidence
Keep private artifacts outside shared Harness. One row per requirement/check; repeat for multiple checks.

| Acceptance ID | Check/scenario | Result (PASS/WARN/FAIL/NOT VERIFIED) | Command or observation | Revision + diff identity | Environment/data/viewport | Local artifact reference | Reviewer/waiver |
| --- | --- | --- | --- | --- | --- | --- | --- |

Record actual exit code where applicable; distinguish automated assertion, visual inspection, mock and real API. Verify artifact existence and current identity; report missing coverage and blockers. No invented PASS or raw sensitive logs. A waiver requires authorized owner and cannot override non-waivable policy.

For risky writes record isolation, verified restoration path where applicable, cleanup and readback. Summarize native gate command/exit, audit, CI head SHA, and uncovered acceptance IDs separately. When comparing visuals, link the approved reference and captured view for the same state and viewport.

For visual corrections include the original mismatch, latest same-state comparison and adjacent regression outcome under the affected acceptance ID.
