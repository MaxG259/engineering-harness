"""Compare two reviewed local Vitest JSON bundles without rerunning tests."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from harness import need, nonempty, read_json


def load_run(directory):
    meta = read_json(directory / "comparison.json")
    gate = read_json(directory / "report.json")
    data = read_json(directory / "vitest.json")
    fields = ("command", "mode", "environment", "config", "dependencies", "fixtures", "check")
    need(all(nonempty(meta.get(key)) for key in fields), "missing comparison inputs")
    need(meta.get("complete") is True, "completion unverified")
    revision = gate.get("revision")
    need(nonempty(revision) and revision == gate.get("end_revision") == meta.get("revision"),
         "unknown or changed snapshot")
    need(gate.get("status") in ("PASS", "FAIL"), "incomplete gate")
    checks = [row for row in gate["checks"] if row["id"] == meta["check"]]
    need(len(checks) == 1, "ambiguous check")
    check = checks[0]
    need(nonempty(meta.get("root")), "missing checkout")
    root = Path(meta["root"])
    need(root.is_absolute(), "expected absolute checkout")
    prefixes = {str(root), root.as_posix()}
    checkout = re.compile(r"(?<![\w./\\])(?:" + "|".join(map(re.escape, prefixes)) + r")[\\/]")
    cases = {}
    failed = {}
    for suite_index, suite in enumerate(data["testResults"]):
        name = Path(suite["name"]).relative_to(root).as_posix()
        need(".." not in Path(name).parts and not suite.get("message"), "suite error")
        suite_failed = False
        for index, case in enumerate(suite["assertionResults"]):
            key = (name, case["fullName"])
            status = case["status"]
            need(nonempty(key[1]) and key not in cases, "ambiguous case")
            need(status in ("passed", "failed", "skipped", "todo"), "unknown case status")
            cases[key] = status
            if status == "failed":
                suite_failed = True
                messages = case["failureMessages"]
                need(isinstance(messages, list) and messages and all(nonempty(m) for m in messages),
                     "missing failure details")
                normalized = [checkout.sub("<root>/", message) for message in messages]
                signature = hashlib.sha256(json.dumps([key, normalized]).encode()).hexdigest()
                failed[signature] = [suite_index, index]
        need(suite["status"] == ("failed" if suite_failed else "passed"), "unattributed suite failure")
    need(failed or "passed" in cases.values(), "no executed tests")
    need(len(cases) == data["numTotalTests"] and len(failed) == data["numFailedTests"]
         and list(cases.values()).count("passed") == data["numPassedTests"], "inconsistent totals")
    verdict = "FAIL" if failed else "PASS"
    need(data["success"] is (not failed) and check["status"] == verdict
         and check["exit_code"] == int(bool(failed)) and (not failed or gate["status"] == "FAIL"),
         "inconsistent or incomplete verdict")
    return tuple(meta[k] for k in fields), cases, failed, (gate["status"], check["exit_code"])


def compare(baseline, current):
    left, before, previous, base_status = load_run(baseline)
    right, after, actual, status = load_run(current)
    need(left == right, "different comparison inputs")
    need(before.keys() == after.keys(), "different test populations")
    for key, result in before.items():
        need(result == after[key] or {result, after[key]} == {"passed", "failed"},
             "changed skip coverage")
    return {"status": "COMPARED", "gate_and_exit": [base_status, status],
            "shared": [[previous[k], actual[k]] for k in sorted(previous.keys() & actual.keys())],
            "new": [actual[k] for k in sorted(actual.keys() - previous.keys())],
            "resolved": [previous[k] for k in sorted(previous.keys() - actual.keys())]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(compare(args.baseline, args.current)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print(json.dumps({"status": "UNKNOWN", "reason": "incomplete or incomparable inputs"}))
        raise SystemExit(2)
