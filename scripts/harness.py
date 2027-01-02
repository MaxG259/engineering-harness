#!/usr/bin/env python3
"""Opt-in local engineering checks; no agent dispatch or remote writes."""
import argparse
import contextlib
import json
import math
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROUTES = {
    "small": ("spec", "implementation", "verification", "finish"),
    "feature": ("spec", "grill", "design", "planning", "implementation",
                "verification", "review", "finish", "retrospective"),
}

class Invalid(ValueError):
    pass

def need(condition, message):
    if not condition:
        raise Invalid(message)

def nonempty(value):
    return isinstance(value, str) and bool(value.strip())

def read_json(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    need(isinstance(value, dict), "expected a JSON object")
    return value

def resolve_flags(config):
    """Only implemented flags are accepted; flags never grant permissions."""
    defaults = {"features": {"runtime": True, "feedback_loop": False, "quality_guardrails": False}, "future": {"strict_handoff_v2": False}}
    need(not (set(config) - set(defaults)), "unknown flag group")
    for group, values in config.items():
        need(isinstance(values, dict), "flag group must be an object")
        for key, value in values.items():
            need(key in defaults[group], f"unknown flag: {group}.{key}")
            need(type(value) is bool, f"flag must be boolean: {group}.{key}")
            defaults[group][key] = value
    return defaults

def git(path, *args, allow_no_repo=False, hook=False):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    if not hook:
        env["GIT_DISCOVERY_ACROSS_FILESYSTEM"] = "1"
    if not hook:
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                    "GIT_PREFIX", "GIT_CEILING_DIRECTORIES"):
            env.pop(key, None)
    p = subprocess.run(["git", "-C", str(path), *args], env=env,
                       capture_output=True, check=False)
    if allow_no_repo and p.returncode and b"not a git repository" in p.stderr:
        return None
    need(p.returncode == 0, "Git check failed; inspect the local environment")
    return p.stdout

def repo_root(path):
    return Path(os.fsdecode(git(path, "rev-parse", "--show-toplevel")).strip()).resolve()

def outside_git(path):
    target = Path(path).resolve()
    # Also inspect ancestry: Git discovery may stop at a filesystem boundary.
    for parent in (target, *target.parents):
        marker = parent / ".git"
        need(not marker.exists() and not marker.is_symlink() and parent.name.lower() != ".git",
             "local state/artifacts must be outside a Git working tree or metadata")
    ancestor = target if target.is_dir() else target.parent
    while not ancestor.exists():
        ancestor = ancestor.parent
    need(git(ancestor, "rev-parse", "--show-toplevel", allow_no_repo=True) is None,
         "local state/artifacts must be outside a Git working tree")
    need(git(ancestor, "rev-parse", "--git-dir", allow_no_repo=True) is None,
         "local state/artifacts must be outside Git metadata")
    return target

def preflight(root, branch=None, revision=None, artifacts=None):
    root = Path(root).resolve(strict=True)
    need(root.is_dir() and repo_root(root) == root, "expected exact checkout root")
    current = git(root, "branch", "--show-current").decode().strip()
    head = git(root, "rev-parse", "HEAD").decode().strip()
    need(bool(current), "detached HEAD; verify the checkout first")
    need(branch is None or branch == current, "unexpected branch")
    need(revision is None or revision == head, "unexpected HEAD")
    if artifacts:
        outside_git(artifacts)
    dirty = bool(git(root, "status", "--porcelain=v1", "--untracked-files=normal"))
    return {"branch": current, "head": head, "dirty": dirty}

def gate_directory(path):
    base = Path(path).resolve(strict=True)
    need(base.is_dir() and (os.name != "nt" or base.drive.lower() == "e:"),
         "expected an existing external directory on E: on Windows")
    return Path(tempfile.mkdtemp(prefix="gate-", dir=outside_git(base)))

def save_report(directory, report):
    pending = directory / "report.tmp"
    pending.write_text(json.dumps(report, separators=(",", ":")), encoding="utf-8")
    pending.replace(directory / "report.json")

def show_tail(path, size):
    with path.open("rb") as stream:
        stream.seek(max(0, stream.seek(0, os.SEEK_END) - size))
        print(path.name, json.dumps(stream.read(size).decode("utf-8", "replace")))

def run_gate(root, config, execute=False, show_output=False, *,
             log_dir=None, tail_bytes=0, revision=None):
    need(0 <= tail_bytes <= 4096 and (not tail_bytes or log_dir),
         "--tail-bytes requires --log-dir and must be 0..4096")
    need(not (show_output and log_dir), "choose --show-output or --log-dir")
    need(execute, "gate execution requires --execute and a reviewed config")
    identity = preflight(root, config.get("branch"), config.get("head"))
    checks = config.get("checks")
    need(isinstance(checks, list) and bool(checks), "checks must be a nonempty list")
    ids = set()
    for step in checks:
        need(isinstance(step, dict), "invalid check")
        name, argv, timeout = step.get("id"), step.get("argv"), step.get("timeout", 600)
        need(nonempty(name) and name not in ids, "invalid or duplicate check id")
        need(isinstance(argv, list) and bool(argv) and all(nonempty(x) for x in argv),
             "argv must be a nonempty array of strings")
        need(type(timeout) is int and 1 <= timeout <= 86400, "invalid timeout")
        ids.add(name)
    print(json.dumps({"checkout": identity}))
    directory = gate_directory(log_dir) if log_dir is not None else None
    if directory:
        report = {"revision": revision or quality_fingerprint(root), "status": "INCOMPLETE",
                  "checks": [{"id": step["id"], "status": "NOT_RUN", "exit_code": None,
                              "duration_ms": None} for step in checks]}
        save_report(directory, report)
        print("Report:", directory / "report.json", flush=True)
    failed = interrupted = False
    for index, step in enumerate(checks):
        before = preflight(root)
        if before["head"] != identity["head"] or before["branch"] != identity["branch"]:
            print("FAIL: checkout identity changed; remaining checks not run")
            failed = True
            break
        code = None
        started = time.monotonic()
        paths = []
        try:
            with contextlib.ExitStack() as stack:
                outputs = [None if show_output else subprocess.DEVNULL] * 2
                if directory:
                    paths = [directory / f"{index}.{kind}.log" for kind in ("stdout", "stderr")]
                    outputs = [stack.enter_context(path.open("xb")) for path in paths]
                try:
                    code = subprocess.run(step["argv"], cwd=Path(root).resolve(), shell=False,
                                          timeout=step.get("timeout", 600), check=False,
                                          stdout=outputs[0], stderr=outputs[1]).returncode
                    status = "PASS" if code == 0 else "FAIL"
                except subprocess.TimeoutExpired:
                    status = "TIMEOUT"
                except (OSError, ValueError):
                    status = "UNAVAILABLE"
                except KeyboardInterrupt:
                    status = "INTERRUPTED"
                    interrupted = True
                if directory:
                    for stream in outputs:
                        os.fsync(stream.fileno())
            if tail_bytes and status != "PASS":
                for path in paths:
                    show_tail(path, tail_bytes)
        except OSError:
            status = "LOG_ERROR"
        elapsed = round((time.monotonic() - started) * 1000)
        if directory:
            report["checks"][index].update(status=status, exit_code=code, duration_ms=elapsed,
                                           logs=[p.name for p in paths if p.is_file()])
            save_report(directory, report)
        detail = f"exit {code}" if status in ("PASS", "FAIL") else status.lower()
        if status == "UNAVAILABLE":
            detail = "command unavailable"
        print(f'{step["id"]}: {"PASS" if status == "PASS" else "FAIL"} ({detail})', flush=True)
        failed |= status != "PASS"
        if directory and status in ("TIMEOUT", "INTERRUPTED"):
            print("Check for surviving child processes before retrying.")
            break
        if interrupted or status == "LOG_ERROR":
            break
    after = preflight(root)
    if after["head"] != identity["head"] or after["branch"] != identity["branch"]:
        print("FAIL: checkout identity changed during checks")
        failed = True
    if directory:
        report["end_revision"] = quality_fingerprint(root)
        if report["revision"] != report["end_revision"]:
            print("FAIL: working tree changed during checks")
            failed = True
        report["status"] = "INTERRUPTED" if interrupted else ("FAIL" if failed else "PASS")
        save_report(directory, report)
    if interrupted:
        return 130
    # Dirty flags alone do not prove identical contents. Human/CI verifies the actual diff.
    print("Gate result applies only to the commands executed; verify the current diff.")
    return 1 if failed else 0

def validate(kind, data, strict_handoff=False):
    fields = {
        "packet": ("task_id", "goal", "revision", "owner", "acceptance", "allowed_paths", "permissions"),
        "handoff": ("task_id", "sender", "receiver", "revision", "summary", "evidence", "next_action", "delivery"),
    }[kind]
    list_fields = {"acceptance", "allowed_paths", "permissions", "evidence"}
    for field in fields:
        value = data.get(field)
        if field in list_fields:
            need(isinstance(value, list), f"missing/invalid {field}")
            if field in ("acceptance", "allowed_paths"):
                need(bool(value) and all(nonempty(x) for x in value), f"invalid {field}")
        else:
            need(nonempty(value), f"missing/invalid {field}")
    if kind == "packet":
        for grant in data["permissions"]:
            need(isinstance(grant, dict) and all(nonempty(grant.get(k)) for k in
                 ("action", "target", "scope", "lifetime", "authority")), "incomplete permission")
    else:
        need(data["delivery"] in ("sent", "acknowledged", "failed"), "invalid delivery state")
        for item in data["evidence"]:
            need(isinstance(item, dict) and nonempty(item.get("source")) and
                 item.get("status") in ("PASS", "WARN", "FAIL", "NOT VERIFIED"),
                 "invalid evidence item")
    if kind == "handoff" and strict_handoff:
        need(data["sender"] != data["receiver"], "strict handoff requires distinct parties")
        need(data["delivery"] == "acknowledged", "strict handoff requires acknowledgement")
        need(bool(data["evidence"]), "strict handoff requires evidence")
    return "Form valid only; permissions, evidence and delivery still require verification."

def validate_state(state):
    route = state.get("route")
    need(isinstance(route, str) and route in ROUTES and nonempty(state.get("task_id")), "invalid state")
    records = state.get("completed")
    need(isinstance(records, list) and len(records) <= len(ROUTES[route]), "invalid completed stages")
    for index, record in enumerate(records):
        need(isinstance(record, dict) and record.get("stage") == ROUTES[route][index],
             "stages must form an ordered prefix")
        need(all(nonempty(record.get(k)) for k in ("actor", "revision", "evidence")),
             "missing stage evidence")
        if record["stage"] == "review":
            implementation = next(x for x in records[:index] if x["stage"] == "implementation")
            need(record["actor"] != implementation["actor"], "reviewer must differ from implementer")
        if record["stage"] in ("review", "finish"):
            verified = next(x for x in records[:index] if x["stage"] == "verification")
            need(verified["revision"] == record["revision"], "stale verification; rewind first")
    return ROUTES[route][len(records)] if len(records) < len(ROUTES[route]) else None

@contextlib.contextmanager
def state_lock(path):
    lock = path.with_name(path.name + ".lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise Invalid("state locked; check the other session before recovering") from exc
    os.close(fd)
    try:
        yield
    finally:
        lock.unlink()

def write_state(path, state):
    fd, tmp = tempfile.mkstemp(prefix=".harness-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def loop_result(state, args):
    following = validate_state(state)
    loop = state["loop"]
    need(not loop["blocked"], "loop escalated; owner decision required")
    need(following in ("verification", "review"), "expected verification or review")
    need(all(nonempty(x) for x in (args.actor, args.revision, args.evidence)), "missing result evidence")
    implementation = next(x for x in state["completed"] if x["stage"] == "implementation")
    need(args.revision == implementation["revision"], "result revision differs from implementation")
    if following == "review":
        need(args.actor != implementation["actor"], "reviewer must differ from implementer")
    if args.result == "PASS":
        state["completed"].append(dict(stage=following, actor=args.actor,
                                       revision=args.revision, evidence=args.evidence))
        validate_state(state)
        return
    need(nonempty(args.finding), "failure requires stable finding identifier")
    repeated = any(x["finding"] == args.finding and x["revision"] == args.revision
                   for x in loop["failures"])
    loop["failures"].append(dict(stage=following, finding=args.finding,
                                 revision=args.revision, evidence=args.evidence, actor=args.actor))
    if repeated or len(loop["failures"]) > loop["budget"]:
        loop["blocked"] = True
        return
    index = ROUTES[state["route"]].index("implementation")
    state["history"].append(dict(reason="feedback: " + args.finding,
                                 invalidated=state["completed"][index:]))
    state["completed"] = state["completed"][:index]

def update_state(args, enabled=False):
    path = outside_git(args.state)
    need(path.parent.is_dir(), "create the approved external state directory first")
    if args.command == "next":
        state = read_json(path)
        following = validate_state(state)
        print("escalated" if state.get("loop", {}).get("blocked") else following or "complete")
        return 0
    with state_lock(path):
        if args.command == "init":
            need(not path.exists() and nonempty(args.task), "state exists or task id is empty")
            state = {"task_id": args.task, "route": args.route, "completed": [], "history": []}
            if enabled:
                need(0 <= args.retry_budget <= 10, "retry budget must be 0..10")
                state["loop"] = dict(budget=args.retry_budget, failures=[], blocked=False)
        else:
            state = read_json(path)
            following = validate_state(state)
            managed = "loop" in state
            need(not managed or enabled, "managed state requires feedback_loop flag")
            need(not state.get("loop", {}).get("blocked"), "loop escalated; owner decision required")
            if args.command == "result":
                need(managed and enabled, "result requires managed state")
                loop_result(state, args)
            elif args.command == "advance":
                need(not managed or following not in ("verification", "review"), "use result for managed checks")
                need(args.stage == following, f"next stage is {following or 'complete'}")
                state["completed"].append({"stage": args.stage, "actor": args.actor,
                                          "revision": args.revision, "evidence": args.evidence})
            else:
                need(not managed, "manual rewind unavailable in managed pilot; escalate to owner")
                index = next((i for i, x in enumerate(state["completed"]) if x["stage"] == args.stage), None)
                need(index is not None and nonempty(args.reason), "rewind requires completed stage and reason")
                need(isinstance(state.get("history"), list), "invalid history")
                state["history"].append({"reason": args.reason, "invalidated": state["completed"][index:]})
                state["completed"] = state["completed"][:index]
        following = validate_state(state)
        write_state(path, state)
    if state.get("loop", {}).get("blocked"):
        print("ESCALATED: retry budget exhausted or unchanged failure; owner decision required.")
        return 1
    print(f"Recorded local state; next: {following or 'complete'}. Evidence is not independently verified.")
    return 0

def forbidden_staged(path):
    name = path.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return ((name == ".env" or name.startswith(".env.")) and
            name not in (".env.example", ".env.template", ".env.sample")) or name.endswith((".pem", ".key", ".p12", ".pfx"))

def staged_guard(root):
    paths = git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z", hook=True)
    blocked = sum(forbidden_staged(os.fsdecode(p)) for p in paths.split(b"\0") if p)
    if blocked:
        print(f"FAIL: {blocked} staged path(s) match sensitive-file patterns; inspect locally.")
        return 1
    print("PASS: staged filename policy only (not a secret-content scan).")
    return 0

def scope_check(root, config):
    root = Path(root).resolve(strict=True)
    preflight(root, config.get("branch"))
    base = config.get("baseline")
    need(isinstance(base, str) and len(base) in (40, 64) and all(c in "0123456789abcdef" for c in base), "baseline must be full commit SHA")
    need(git(root, "merge-base", base, "HEAD").decode().strip() == base, "baseline is not an ancestor")
    allowed, protected = config.get("allowed_paths"), config.get("protected_paths", [])
    for paths in (allowed, protected):
        need(isinstance(paths, list) and all(nonempty(p) and not p.startswith("/") and "\\" not in p and ":" not in p and all(x not in ("", ".", "..") for x in p.rstrip("/").split("/")) for p in paths), "invalid scope paths")
    need(bool(allowed), "empty allowed scope")
    def matches(path, patterns):
        return any(path == p or (p.endswith("/") and path.startswith(p)) for p in patterns)
    changed = set()
    for raw in (git(root, "diff", "--no-renames", "--name-only", "-z", base, "--"),
                git(root, "diff", "--cached", "--no-renames", "--name-only", "-z", base, "--"),
                git(root, "ls-files", "--others", "--exclude-standard", "-z")):
        changed.update(os.fsdecode(p) for p in raw.split(b"\0") if p)
    violations = sorted(p for p in changed if not matches(p, allowed) or matches(p, protected) or forbidden_staged(p))
    print(json.dumps({"status": "FAIL" if violations else "PASS", "changed_count": len(changed), "violations": violations}, ensure_ascii=True))
    return int(bool(violations))

def canonical_readback(fields):
    # JSON distinguishes false from 0 and an absent key from an explicit null.
    try:
        return json.dumps(fields, sort_keys=True, allow_nan=False)
    except ValueError as exc:
        raise Invalid("invalid readback value") from exc


def spec_check(config, evidence, revision):
    ids = config.get("acceptance_ids")
    need(isinstance(ids, list) and bool(ids) and all(nonempty(x) for x in ids) and len(set(ids)) == len(ids), "invalid acceptance IDs")
    need(nonempty(revision), "missing revision")
    rows = evidence.get("checks")
    need(isinstance(rows, list), "missing checks")
    visual = config.get("visual_checks", {})
    need(isinstance(visual, dict), "invalid visual checks")
    for key, scenarios in visual.items():
        need(key in ids and isinstance(scenarios, dict) and bool(scenarios)
             and all(nonempty(name) and nonempty(size) for name, size in scenarios.items()), "invalid visual scenarios")
    readbacks = config.get("readback_checks", {})
    need(isinstance(readbacks, dict), "invalid readback checks")
    for key, check in readbacks.items():
        need(key in ids and isinstance(check, dict) and nonempty(check.get("environment"))
             and isinstance(check.get("expected"), dict) and bool(check["expected"])
             and all(nonempty(field) for field in check["expected"]), "invalid readback requirement")
    missing_readbacks = set(readbacks)
    captures = {}
    pending = {key: set(scenarios) for key, scenarios in visual.items()}
    covered, failed = set(), set()
    for row in rows:
        need(isinstance(row, dict) and isinstance(row.get("id"), str) and row["id"] in ids, "unknown acceptance ID")
        need(row.get("status") in ("PASS", "FAIL", "WARN", "NOT VERIFIED"), "invalid status")
        need(all(nonempty(row.get(k)) for k in ("revision", "evidence")), "missing evidence reference")
        if row["revision"] != revision or row["status"] != "PASS":
            failed.add(row["id"])
        else:
            covered.add(row["id"])
            if "readback" in row and row["id"] in readbacks:
                key = row["id"]
                requirement = readbacks[key]
                observed = row["readback"]
                need(isinstance(observed, dict), "invalid readback")
                if (row.get("mode") != "live" or row.get("environment") != requirement["environment"]
                        or canonical_readback(observed) != canonical_readback(requirement["expected"])):
                    failed.add(key)
                else:
                    missing_readbacks.discard(key)
            if row["id"] in visual and "scenario" in row:
                key = row["id"]
                need(nonempty(row["scenario"]) and row["scenario"] in visual[key], "unexpected visual scenario")
                need(all(nonempty(row.get(field)) for field in ("reference", "viewport", "inspection")),
                     "missing visual inspection details")
                size = visual[key][row["scenario"]]
                need(row["viewport"] == size, "unexpected visual viewport")
                need(captures.setdefault(row["evidence"], size) == size, "capture reused across viewports")
                pending[key].discard(row["scenario"])
    for key, remaining in pending.items():
        if remaining:
            failed.add(key)
            print(json.dumps({"id": key, "missing_visual": sorted(remaining)}), file=sys.stderr)
    if missing_readbacks:
        failed.update(missing_readbacks)
        print(json.dumps({"missing_readback": sorted(missing_readbacks)}), file=sys.stderr)
    missing = sorted(set(ids) - covered)
    print(json.dumps({"status": "FAIL" if missing or failed else "PASS", "missing": missing, "failed_or_stale": sorted(failed), "limitation": "reference coverage only; semantic evidence not verified"}))
    return int(bool(missing or failed))

def performance_check(config, baseline, current):
    metrics = config.get("metrics")
    need(isinstance(metrics, list) and bool(metrics), "missing performance budgets")
    need(nonempty(baseline.get("environment")) and baseline.get("environment") == current.get("environment"), "incomparable performance environment")
    need(nonempty(baseline.get("workload")) and baseline.get("workload") == current.get("workload"), "incomparable workload")
    failed, seen = [], set()
    for metric in metrics:
        need(isinstance(metric, dict), "invalid metric")
        name = metric.get("id")
        need(nonempty(name) and name not in seen, "invalid metric ID")
        seen.add(name)
        direction = metric.get("direction")
        need(direction in ("lower", "higher"), "invalid metric direction")
        values = [baseline.get("values", {}).get(name), current.get("values", {}).get(name), metric.get("max_regression_pct")]
        need(all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values), "invalid metric value")
        old, new, budget = values
        need(old > 0, "baseline must be positive")
        delta = (new - old) / old * 100 * (1 if direction == "lower" else -1)
        if delta > budget:
            failed.append(name)
    print(json.dumps({"status": "FAIL" if failed else "PASS", "regressions": failed}))
    return int(bool(failed))

def quality_fingerprint(root):
    # Include tracked changes, index and nonignored untracked content.
    h = hashlib.sha256()
    for args in (("rev-parse", "HEAD"), ("diff", "--binary", "HEAD", "--"),
                 ("diff", "--cached", "--binary", "HEAD", "--")):
        h.update(git(root, *args))
    for raw in sorted(git(root, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0")):
        if raw:
            p = Path(root) / os.fsdecode(raw)
            need(not p.is_symlink() and p.is_file(), "unsupported untracked path")
            h.update(raw + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()

def quality_gate(root, config, evidence, execute, phase, log_dir=None, tail_bytes=0):
    need(execute, "quality gate requires --execute and reviewed config")
    identity = preflight(root, config.get("branch"))
    before = quality_fingerprint(root)
    need(evidence.get("revision") == before, "stale acceptance evidence")
    if scope_check(root, config) or spec_check(config, evidence, before):
        return 1
    groups = config.get("gate_groups")
    need(isinstance(groups, dict), "missing gate groups")
    names = ["regression"] if phase == "verification" else ["regression", "release"]
    checks = []
    for name in names:
        group = groups.get(name)
        need(isinstance(group, list) and bool(group), "missing required gate group: " + name)
        checks.extend(group)
    if "performance" in config:
        perf = config["performance"]
        if performance_check(perf, evidence.get("performance_baseline", {}), evidence.get("performance_current", {})):
            return 1
    code = run_gate(root, {"branch": identity["branch"], "head": identity["head"], "checks": checks}, True,
                    log_dir=log_dir, tail_bytes=tail_bytes, revision=before)
    if log_dir is not None:
        return code
    need(before == quality_fingerprint(root), "working tree changed during quality gate")
    return code

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flags", help="explicit path to reviewed local flag JSON")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("flags")
    p = sub.add_parser("fingerprint")
    p.add_argument("--root", required=True)
    p = sub.add_parser("quality-gate")
    p.add_argument("--root", required=True)
    p.add_argument("--config", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--phase", choices=("verification", "release"), required=True)
    quality_parser = p
    p = sub.add_parser("performance-check")
    p.add_argument("--config", required=True)
    p.add_argument("--baseline", required=True)
    p.add_argument("--current", required=True)
    p = sub.add_parser("scope-check")
    p.add_argument("--root", required=True)
    p.add_argument("--config", required=True)
    p = sub.add_parser("spec-check")
    p.add_argument("--config", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--revision", required=True)
    p = sub.add_parser("preflight")
    p.add_argument("--root", required=True)
    p.add_argument("--branch")
    p.add_argument("--revision")
    p.add_argument("--artifacts")
    p = sub.add_parser("gate")
    p.add_argument("--root", required=True)
    p.add_argument("--config", required=True)
    for gate_parser in (p, quality_parser):
        gate_parser.add_argument("--execute", action="store_true")
        gate_parser.add_argument("--log-dir")
        gate_parser.add_argument("--tail-bytes", type=int, default=0)
    p.add_argument("--show-output", action="store_true")
    p = sub.add_parser("validate")
    p.add_argument("kind", choices=("packet", "handoff"))
    p.add_argument("file")
    p.add_argument("--root", help="compare handoff revision with the current checkout fingerprint")
    p = sub.add_parser("staged-guard")
    p.add_argument("--root", required=True)
    for command in ("init", "next", "advance", "rewind", "result"):
        p = sub.add_parser(command)
        p.add_argument("--state", required=True)
        if command == "init":
            p.add_argument("--task", required=True)
            p.add_argument("--retry-budget", type=int, default=2)
            p.add_argument("--route", choices=ROUTES, required=True)
        if command in ("advance", "rewind"):
            p.add_argument("--stage", required=True)
        if command == "result":
            p.add_argument("--result", choices=("PASS", "FAIL"), required=True)
            p.add_argument("--finding")
        if command in ("advance", "result"):
            for arg in ("actor", "revision", "evidence"):
                p.add_argument("--" + arg, required=True)
        if command == "rewind":
            p.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    try:
        flags = resolve_flags(read_json(args.flags) if args.flags else {})
        if args.command == "flags":
            print(json.dumps(flags, indent=2))
            return 0
        need(args.command == "staged-guard" or flags["features"]["runtime"], "optional runtime disabled; use approved project checks")
        if args.command in ("fingerprint", "quality-gate", "performance-check"):
            need(flags["features"]["quality_guardrails"], "quality_guardrails flag disabled")
            if args.command == "fingerprint":
                preflight(args.root)
                print(quality_fingerprint(args.root))
                return 0
            if args.command == "performance-check":
                return performance_check(read_json(args.config), read_json(args.baseline), read_json(args.current))
            return quality_gate(args.root, read_json(args.config), read_json(args.evidence), args.execute, args.phase,
                                args.log_dir, args.tail_bytes)
        if args.command in ("scope-check", "spec-check"):
            need(flags["features"]["quality_guardrails"], "quality_guardrails flag disabled")
            config = read_json(args.config)
            if args.command == "scope-check":
                return scope_check(args.root, config)
            return spec_check(config, read_json(args.evidence), args.revision)
        if args.command == "preflight":
            print(json.dumps(preflight(args.root, args.branch, args.revision, args.artifacts)))
        elif args.command == "gate":
            return run_gate(args.root, read_json(args.config), args.execute, args.show_output,
                            log_dir=args.log_dir, tail_bytes=args.tail_bytes)
        elif args.command == "validate":
            data = read_json(args.file)
            message = validate(args.kind, data, flags["future"]["strict_handoff_v2"])
            if args.root is not None:
                need(args.kind == "handoff", "--root requires a handoff")
                need(flags["features"]["quality_guardrails"], "quality_guardrails flag disabled")
                preflight(args.root)
                need(data["revision"] == quality_fingerprint(args.root), "stale handoff fingerprint")
                print("Handoff fingerprint matches the checkout.")
            print(message)
        elif args.command == "staged-guard":
            return staged_guard(args.root)
        else:
            return update_state(args, flags["features"]["feedback_loop"])
        return 0
    except KeyboardInterrupt:
        return 130
    except (Invalid, OSError, json.JSONDecodeError, UnicodeError) as exc:
        print(f"FAIL: {exc if isinstance(exc, Invalid) else 'invalid local file or environment'}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
