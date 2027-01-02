# Active task state (local)
## Current resume checkpoint (replace in place)
Coordinator is the single writer. Link this section from handoffs. Workers return scoped deltas.
- Task ID, spec, phase, owner, baseline revision, active Harness pin, profile and skills
- Packet status, dependencies, checkpoint reason and minimal resume inputs
- Target absolute root, branch, HEAD, diff identity, owned paths and unrelated changes
- Current goal and acceptance IDs, governing decision/source, permissions and expiry
- Last verified check with snapshot, mode and artifact, superseded evidence and open failures
- Pending correction, required recheck and adjacent scenario, owner and next executable action
- Running processes or cleanup if relevant, unresolved blockers, last acknowledged delivery
- Requirements delta if changed, source revision, owner, affected IDs and packets. Link superseded decisions in history.

Use explicit unknown or inapplicable values. Keep private details in approved local state. Refresh on changed decisions, material verification or transfer. Recipient checks actual Git state and evidence before acknowledging. For another checkout revalidate paths, base, diff and permissions there.
