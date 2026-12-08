#!/usr/bin/env python3
"""Local, opt-in retrospective analytics. No network, agent dispatch or Git writes."""
import argparse
import json
import re
import statistics
import sys
from pathlib import Path

from harness import Invalid, need, outside_git, read_json, resolve_flags, state_lock, write_state

METRICS = ("elapsed_seconds", "input_tokens", "output_tokens", "cached_input_tokens",
           "human_interventions", "retries", "review_findings")
QUALITY = ("acceptance_total", "acceptance_passed", "regressions", "required_gates_passed")
PATTERNS = {
    "context_overload": ("rules/efficiency.md", "Reduce loaded context; test progressive disclosure."),
    "context_loss": ("rules/efficiency.md", "Improve checkpoint and resume evidence."),
    "ownership_conflict": ("workflows/lifecycle.md", "Tighten packet ownership and dependency ordering."),
    "requirements_gap": ("templates/spec.md", "Improve acceptance traceability."),
    "ui_rework": ("rules/frontend.md", "Test a targeted visual quality gate."),
    "backend_security": ("rules/backend.md", "Test a targeted negative authorization check."),
    "backend_integrity": ("rules/backend.md", "Test a targeted real-storage integrity check."),
    "verification_gap": ("rules/verification.md", "Strengthen actual evidence requirements."),
    "tool_failure": ("docs/setup.md", "Verify tool capabilities and fallback before dispatch."),
    "other": (None, "Investigate root cause before proposing a rule."),
}

def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", value) is not None

def exact(obj, keys, label):
    need(isinstance(obj, dict) and set(obj) == set(keys), "invalid " + label + " fields")

def count(value):
    return type(value) is int and value >= 0

def validate_run(run):
    exact(run, ("schema", "task_id", "run_id", "harness_revision", "cohort", "metrics",
                "quality", "patterns"), "run")
    need(type(run["schema"]) is int and run["schema"] == 1, "unsupported schema")
    for key in ("task_id", "run_id", "harness_revision", "cohort"):
        need(identifier(run[key]), "invalid " + key)
    need(re.fullmatch(r"[0-9a-f]{40}", run["harness_revision"]) is not None, "expected pinned Git SHA")
    exact(run["metrics"], METRICS, "metrics")
    for value in run["metrics"].values():
        need(value is None or count(value), "metrics must be nonnegative integers or null")
    m = run["metrics"]
    need(m["cached_input_tokens"] is None or (m["input_tokens"] is not None and
         m["cached_input_tokens"] <= m["input_tokens"]), "invalid cached token count")
    exact(run["quality"], QUALITY, "quality")
    q = run["quality"]
    for key in QUALITY[:-1]:
        need(q[key] is None or count(q[key]), "invalid quality count")
    need(q["required_gates_passed"] is None or type(q["required_gates_passed"]) is bool,
         "invalid required gate result")
    need((q["acceptance_total"] is None) == (q["acceptance_passed"] is None),
         "acceptance counts must both be known or unknown")
    if q["acceptance_total"] is not None:
        need(q["acceptance_total"] > 0 and q["acceptance_passed"] <= q["acceptance_total"],
             "invalid acceptance coverage")
    need(isinstance(run["patterns"], list), "patterns must be a list")
    need(all(isinstance(x, str) and x in PATTERNS for x in run["patterns"]), "unknown pattern")
    need(len(set(run["patterns"])) == len(run["patterns"]), "duplicate pattern")
    return run

def load_store(path):
    if not path.exists():
        return {"schema": 1, "runs": []}
    store = read_json(path)
    exact(store, ("schema", "runs"), "store")
    need(type(store["schema"]) is int and store["schema"] == 1 and isinstance(store["runs"], list),
         "invalid store schema")
    seen = set()
    for run in store["runs"]:
        validate_run(run)
        need(run["run_id"] not in seen, "duplicate run id in store")
        seen.add(run["run_id"])
    return store

def record(path, run):
    validate_run(run)
    with state_lock(path):
        store = load_store(path)
        existing = next((r for r in store["runs"] if r["run_id"] == run["run_id"]), None)
        if existing is not None:
            need(existing == run, "run id already recorded with different data")
            return False
        store["runs"].append(run)
        write_state(path, store)
        return True

def analyze(runs, minimum=2):
    need(type(minimum) is int and minimum >= 2, "minimum distinct tasks must be at least two")
    candidates = []
    for pattern, (target, hypothesis) in PATTERNS.items():
        affected = {r["task_id"] for r in runs if pattern in r["patterns"]}
        if len(affected) >= minimum:
            candidates.append({"pattern": pattern, "distinct_tasks": len(affected),
                               "target": target, "hypothesis": hypothesis,
                               "status": "candidate_requires_review"})
    return sorted(candidates, key=lambda x: (-x["distinct_tasks"], x["pattern"]))

def quality_ok(run):
    q = run["quality"]
    return (q["required_gates_passed"] is True and q["regressions"] == 0
            and q["acceptance_total"] is not None
            and q["acceptance_total"] == q["acceptance_passed"])

def compare(runs, baseline, candidate, cohort, minimum=2):
    need(baseline != candidate, "use distinct revisions")
    need(minimum >= 2, "minimum pairs must be at least two")
    groups = {}
    for r in runs:
        if r["cohort"] == cohort and r["harness_revision"] in (baseline, candidate):
            key = (r["task_id"], r["harness_revision"])
            need(key not in groups, "ambiguous repeated trial: use distinct fixture/task identifiers")
            groups[key] = r
    tasks = sorted({t for t, rev in groups if (t, baseline) in groups and (t, candidate) in groups})
    pairs = [(groups[t, baseline], groups[t, candidate]) for t in tasks]
    deltas = {}
    for metric in METRICS:
        values = [(a["metrics"][metric], b["metrics"][metric]) for a, b in pairs
                  if a["metrics"][metric] is not None and b["metrics"][metric] is not None]
        deltas[metric] = {"known_pairs": len(values),
                          "median_candidate_minus_baseline": statistics.median(
                              [b-a for a,b in values]) if values else None}
    def regressed(a, b):
        qa, qb = a["quality"], b["quality"]
        return (qb["required_gates_passed"] is False
                or (qb["regressions"] is not None and qb["regressions"] > 0)
                or (qb["acceptance_total"] is not None
                    and qb["acceptance_passed"] != qb["acceptance_total"])
                or (qa["acceptance_total"] is not None and qb["acceptance_total"] is not None
                    and qa["acceptance_total"] != qb["acceptance_total"]))
    blocked = any(regressed(a,b) for a,b in pairs)
    complete = len(pairs) >= minimum and all(quality_ok(a) and quality_ok(b) for a,b in pairs)
    status = "quality_blocked" if blocked else ("ready_for_human_review" if complete else "insufficient_evidence")
    return {"cohort": cohort, "matched_pairs": len(pairs), "metrics": deltas, "status": status,
            "automatic_promotion": False}

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", required=True, help="approved local JSON outside Git")
    p.add_argument("--flags", help="same optional runtime flags as harness.py")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("record")
    s.add_argument("observation")
    s = sub.add_parser("analyze")
    s.add_argument("--minimum", type=int, default=2)
    s = sub.add_parser("compare")
    for key in ("baseline", "candidate", "cohort"):
        s.add_argument("--"+key, required=True)
    s.add_argument("--minimum", type=int, default=2)
    args = p.parse_args(argv)
    try:
        flags = resolve_flags(read_json(args.flags) if args.flags else {})
        need(flags["features"]["runtime"], "optional runtime disabled")
        path = outside_git(args.store)
        need(path.parent.is_dir(), "create approved external store directory first")
        if args.command == "record":
            result = {"recorded": record(path, read_json(outside_git(args.observation)))}
        else:
            runs = load_store(path)["runs"]
            if args.command == "analyze":
                result = {"runs": len(runs), "candidates": analyze(runs, args.minimum)}
            else:
                result = compare(runs, args.baseline, args.candidate, args.cohort, args.minimum)
        print(json.dumps(result, indent=2))
        return 0
    except (Invalid, OSError, UnicodeError, json.JSONDecodeError):
        print("FAIL: invalid local observation, configuration, state or environment; inspect locally.",
              file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
