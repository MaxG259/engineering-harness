"""Opt-in local Codex telemetry. Explicit task boundaries; no hooks."""
import argparse
import hashlib
import json
import sqlite3
import subprocess
from pathlib import Path
from contextlib import contextmanager
from harness import outside_git
from improvement import record, METRICS, QUALITY

def digest(data):
    return hashlib.sha256(data).hexdigest()

def opaque(*parts):
    return digest(json.dumps(parts, separators=(",", ":")).encode())[:32]

def connect(path):
    c = sqlite3.connect(outside_git(str(path)), timeout=30)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS telemetry_runs(id TEXT PRIMARY KEY, project TEXT, task TEXT, sha TEXT, cohort TEXT, phase TEXT, closed INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS telemetry_bindings(provider TEXT, session TEXT, turn TEXT, run TEXT, phase TEXT, agent TEXT, expected_model TEXT, PRIMARY KEY(provider,session,turn));
    CREATE TABLE IF NOT EXISTS telemetry_usage(provider TEXT, session TEXT, response TEXT, turn TEXT, model TEXT, inp INTEGER, out INTEGER, cached INTEGER, PRIMARY KEY(provider,session,response));
    CREATE TABLE IF NOT EXISTS telemetry_done(provider TEXT, session TEXT, turn TEXT, PRIMARY KEY(provider,session,turn));
    CREATE TABLE IF NOT EXISTS telemetry_checkpoints(path TEXT PRIMARY KEY, session TEXT, offset INTEGER, digest TEXT);
    """)
    return c

@contextmanager
def transaction(c):
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.commit()
    except BaseException:
        c.rollback()
        raise

def start(c, run, project, task, cohort, root):
    root = Path(root).resolve()
    sha = subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"], text=True).strip()
    if subprocess.check_output(["git","-C",str(root),"status","--porcelain"], text=True).strip():
        raise ValueError("Harness checkout must be clean")
    with transaction(c):
        c.execute("INSERT INTO telemetry_runs VALUES (?,?,?,?,?,?,0)",(run,project,task,sha,cohort,"spec"))
    return sha

def active(c, run):
    row = c.execute("SELECT phase,closed FROM telemetry_runs WHERE id=?",(run,)).fetchone()
    if not row or row[1]:
        raise ValueError("run missing or closed")
    return row[0]

def stage(c, run, phase):
    if phase not in ("spec","grill","design","planning","implementation","verification","review","finish","retrospective"):
        raise ValueError("unknown phase")
    with transaction(c):
        active(c,run)
        c.execute("UPDATE telemetry_runs SET phase=? WHERE id=?",(phase,run))

def bind(c, run, session, turn, agent, model):
    with transaction(c):
        phase = active(c,run)
        values = ("codex",session,turn,run,phase,agent,model)
        old = c.execute("SELECT * FROM telemetry_bindings WHERE provider=? AND session=? AND turn=?",values[:3]).fetchone()
        if old and old != values:
            raise ValueError("conflicting binding")
        c.execute("INSERT OR IGNORE INTO telemetry_bindings VALUES (?,?,?,?,?,?,?)",values)

def scan(c, path, session):
    path = Path(path).resolve()
    with transaction(c), path.open("rb") as f:
        row = c.execute("SELECT session,offset,digest FROM telemetry_checkpoints WHERE path=?",(str(path),)).fetchone()
        offset = row[1] if row else 0
        h = hashlib.sha256()
        remaining = offset
        while remaining:
            chunk = f.read(min(remaining,65536))
            if not chunk:
                raise ValueError("truncated rollout")
            h.update(chunk)
            remaining -= len(chunk)
        if row and (row[0]!=session or h.hexdigest()!=row[2]):
            raise ValueError("changed rollout prefix or session")
        while True:
            line = f.readline()
            if not line.endswith(b"\n"):
                break
            obj = json.loads(line)
            p = obj.get("payload") or {}
            typ = obj.get("type")
            if typ == "token_usage_record":
                turn,rid,model = (p.get(k) for k in ("turn_id","response_id","model"))
                u = p.get("usage") or {}
                vals = [u.get(k) for k in ("input_tokens","output_tokens","cached_input_tokens")]
                if model is None:
                    model = "UNKNOWN"
                if p.get("session_id") != session or not all(isinstance(v,str) and v.strip() for v in (turn,rid,model)) or not all(type(v) is int and v>=0 for v in vals) or vals[2]>vals[0]:
                    raise ValueError("invalid usage at offset "+str(offset))
                values = ("codex",session,rid,turn,model,*vals)
                old = c.execute("SELECT * FROM telemetry_usage WHERE provider=? AND session=? AND response=?",values[:3]).fetchone()
                if old and old!=values:
                    raise ValueError("conflicting response")
                if not old and c.execute("SELECT 1 FROM telemetry_done WHERE provider=? AND session=? AND turn=?",("codex",session,turn)).fetchone():
                    raise ValueError("late usage after completion")
                c.execute("INSERT OR IGNORE INTO telemetry_usage VALUES (?,?,?,?,?,?,?,?)",values)
            elif typ=="event_msg" and p.get("type")=="task_complete":
                if p.get("session_id",session)!=session or not p.get("turn_id"):
                    raise ValueError("invalid completion")
                c.execute("INSERT OR IGNORE INTO telemetry_done VALUES (?,?,?)",("codex",session,p["turn_id"]))
            h.update(line)
            offset += len(line)
        c.execute("INSERT OR REPLACE INTO telemetry_checkpoints VALUES (?,?,?,?)",(str(path),session,offset,h.hexdigest()))
    return offset

def report(c,run):
    return c.execute("""SELECT b.phase,b.agent,u.model,COUNT(*),SUM(u.inp),SUM(u.out),SUM(u.cached)
    FROM telemetry_bindings b JOIN telemetry_usage u USING(provider,session,turn)
    JOIN telemetry_done d USING(provider,session,turn) WHERE b.run=? GROUP BY b.phase,b.agent,u.model""",(run,)).fetchall()

def summary(c, run):
    """Report only completed usage. Bound coverage cannot detect omitted sessions."""
    c.execute("SAVEPOINT usage_summary")
    try:
        return _summary_snapshot(c, run)
    finally:
        c.execute("RELEASE usage_summary")


def _summary_snapshot(c, run):
    if not c.execute("SELECT 1 FROM telemetry_runs WHERE id=?", (run,)).fetchone():
        raise ValueError("unknown run")
    bound, complete = c.execute("""
        SELECT COUNT(*), COUNT(CASE WHEN EXISTS (SELECT 1 FROM telemetry_usage u
            WHERE u.provider=b.provider AND u.session=b.session AND u.turn=b.turn) THEN d.turn END) FROM telemetry_bindings b
        LEFT JOIN telemetry_done d USING(provider,session,turn)
        WHERE b.run=?
    """, (run,)).fetchone()
    groups = []
    for phase, agent, model, responses, inputs, outputs, cached in report(c, run):
        groups.append(dict(phase=phase, agent=agent, model=model, responses=responses,
                           input_tokens=inputs, cached_input_tokens=cached,
                           uncached_input_tokens=inputs - cached, output_tokens=outputs))
    groups.sort(key=lambda row: row["uncached_input_tokens"], reverse=True)
    attributed = all(group["model"].strip().upper() != "UNKNOWN" for group in groups)
    return dict(bound_turns=bound, measured_turns=complete,
                coverage="BOUND_ONLY" if bound and bound == complete and attributed else "UNKNOWN",
                completed_usage=groups)


def finish(c, run, root, inventory):
    with transaction(c):
        active(c,run)
        # Recheck under the write lock so a new binding cannot slip past verify.
        result = verify(c, run, root, inventory)
        if result["incomplete_turns"]:
            raise ValueError("missing completed usage")
        if not result["ready_for_review"]:
            raise ValueError("telemetry verification failed, run verify for details")
        c.execute("UPDATE telemetry_runs SET closed=1 WHERE id=?",(run,))

def verify(c, run, root, inventory):
    """Compare explicit coordinator inventory with captured completed turns."""
    c.execute("SAVEPOINT verify_inventory")
    try:
        return _verify_snapshot(c, run, root, inventory)
    finally:
        c.execute("RELEASE verify_inventory")


def _verify_snapshot(c, run, root, inventory):
    row = c.execute("SELECT sha FROM telemetry_runs WHERE id=?", (run,)).fetchone()
    if not row:
        raise ValueError("unknown run")
    root = Path(root).resolve()
    sha = subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"], text=True).strip()
    clean = not subprocess.check_output(["git","-C",str(root),"status","--porcelain"], text=True).strip()
    expected = json.loads(outside_git(str(inventory)).read_text(encoding="utf-8"))
    if not isinstance(expected,list) or not expected:
        raise ValueError("nonempty independent turn inventory required")
    keys = set()
    seen = set()
    for item in expected:
        if not isinstance(item,dict) or set(item) != {"session","turn","agent"} or not all(isinstance(v,str) and v.strip() for v in item.values()):
            raise ValueError("invalid inventory entry")
        key = (item["session"],item["turn"],item["agent"])
        if key[:2] in seen:
            raise ValueError("duplicate inventory entry")
        seen.add(key[:2])
        keys.add(key)
    bound = set(c.execute("SELECT session,turn,agent FROM telemetry_bindings WHERE run=?", (run,)))
    complete = set(c.execute("""SELECT DISTINCT b.session,b.turn,b.agent
        FROM telemetry_bindings b JOIN telemetry_usage u USING(provider,session,turn)
        JOIN telemetry_done d USING(provider,session,turn) WHERE b.run=?""",(run,)))
    mismatch = c.execute("""SELECT COUNT(*) FROM telemetry_bindings b JOIN telemetry_usage u
        USING(provider,session,turn) WHERE b.run=? AND
        (b.expected_model IS NOT u.model OR upper(trim(u.model))='UNKNOWN')""",(run,)).fetchone()[0]
    return {"revision_matches":sha == row[0],"checkout_clean":clean,
            "expected_turns":len(keys),"bound_turns":len(bound),"completed_turns":len(complete),
            "missing_bindings":len(keys-bound),"unexpected_bindings":len(bound-keys),
            "incomplete_turns":len(bound-complete),"model_mismatches":mismatch,
            "inventory_matches":keys == bound == complete,
            "ready_for_review":clean and sha == row[0] and keys == bound == complete and mismatch == 0,
            "live_activation_proven":False}

def export(c,run,store,retrospective=None):
    project,task,sha,cohort,closed=c.execute("SELECT project,task,sha,cohort,closed FROM telemetry_runs WHERE id=?",(run,)).fetchone()
    if not closed:
        raise ValueError("finish run first")
    rows=report(c,run)
    metrics=dict.fromkeys(METRICS)
    for i,k in enumerate(("input_tokens","output_tokens","cached_input_tokens"),4):
        metrics[k]=sum(row[i] for row in rows)
    observation={"schema":1,"task_id":"task-"+opaque(project,task),"run_id":"taskrun-"+opaque(project,run),"harness_revision":sha,"cohort":"cohort-"+opaque(project,cohort),"metrics":metrics,"quality":dict.fromkeys(QUALITY),"patterns":[]}
    if retrospective is not None:
        extra=json.loads(outside_git(str(retrospective)).read_text(encoding="utf-8"))
        if not isinstance(extra,dict) or set(extra)!={"metrics","quality","patterns"} or not isinstance(extra["metrics"],dict):
            raise ValueError("invalid retrospective fields")
        allowed=set(METRICS)-{"input_tokens","output_tokens","cached_input_tokens"}
        if not set(extra["metrics"]) <= allowed:
            raise ValueError("retrospective cannot override measured tokens")
        observation["metrics"].update(extra["metrics"])
        observation["quality"]=extra["quality"]
        observation["patterns"]=extra["patterns"]
    return record(outside_git(str(store)),observation)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",required=True)
    s=p.add_subparsers(dest="cmd",required=True)
    commands = {
        "start": ("run", "project", "task", "cohort", "root"),
        "stage": ("run", "phase"),
        "bind": ("run", "session", "turn", "agent", "model"),
        "scan": ("path", "session"),
        "summary": ("run",),
        "report": ("run",),
        "verify": ("run", "root", "inventory"),
        "finish": ("run", "root", "inventory"),
        "export": ("run", "store"),
    }
    for name,keys in commands.items():
        sub=s.add_parser(name)
        for key in keys:
            sub.add_argument("--"+key,required=True)
        if name=="export":
            sub.add_argument("--retrospective")
    a=p.parse_args()
    with connect(a.db) as c:
        args=[getattr(a,k) for k in commands[a.cmd]]
        if a.cmd=="export": args.append(a.retrospective)
        result=globals()[a.cmd](c,*args)
        print(json.dumps(result))
        if a.cmd=="verify" and not result["ready_for_review"]:
            raise SystemExit(2)
if __name__=="__main__":
    main()
