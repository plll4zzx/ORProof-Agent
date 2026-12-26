"""Fixed-instance and program-family ORProof adapter for trusted local projects."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile

LEGACY = "0526a4707336fa7ba14fc7b30bc6c33177d49f9c"
PIN = "64f86e016b1125ecd1ed9acd7a7a68955e11258c"
BASELINES = {
    PIN: "59d71a6dc976ed89d7165b72b0d14a21dfcc00f2aa49c1f964d9285af18560b5",
    LEGACY: "feb070f8c33aaed96a015a6153c9f17ee198f298ea567398347b70f33e35fbd2",
    "ba55eae5a19b0f6b9f683b40046cd3ccea994ee6": "c4b73abf967b655338a90554f7b3a7f560a62718240641a68f0197d3c1468827",
}
# The inventory also covers admitted additions. It differs from the baseline ID.
INVENTORIES = {
    PIN: "e4a398c0c4fd31ed69cf3683c22929333996ab5261d2a134a0285ac91c222b65",
    LEGACY: "4c98a6202933b68c6ef2fa88c0de484256874a4386e920f50d5976d73ca57745",
    "ba55eae5a19b0f6b9f683b40046cd3ccea994ee6": "5400aeb4588efceb3c97531df4d7c023a1d12bd01dee91abc06e2161fc2aa6a6",
}
PINS = tuple(BASELINES)
EXPECTED = {"check": "lowered", "run": "executed", "prove": "instance_checked"}
TARGETS = ("ORProof.Expected", "ORProof.StackDecode", "ORProof.Semantics")


FAMILY_TARGETS = (*TARGETS,"ORProof","ORProof.FamilyCost","ORProof.StackPaths")
DECLARATIONS = ("problem","contract","analysis")


def family_result(folder, cli, report, action, hashes):
    """Bind the core verdict to the original bytes, including any execution sample."""
    expected = "family_checked" if action=="prove" else EXPECTED[action]
    if cli.get("status")!=expected or report.get("input") is not None:
        return False
    if not (folder/"ir.json").is_file():
        return False
    ir = json.loads((folder/"ir.json").read_bytes())
    if (ir.get("model")!=list(hashes.values()) or ir.get("id")!=report["revision"]
            or ir.get("typed",{}).get("task")!=report["task"]):
        return False
    if action!="prove":
        return True
    if not (folder/"family.json").is_file():
        return False
    proof = json.loads((folder/"family.json").read_bytes())
    return (cli.get("family")==report.get("family")==proof.get("program_theorem")=="proved"
            and report.get("backend") and proof.get("backend")==report["backend"]
            and report.get("math_audit","accepted")=="accepted")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, obj):
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def validate(program, modules):
    names = {"candidate.orp"}
    if not program.strip() or len(modules) > 31:
        raise ValueError("Expected a nonempty program and at most 31 sibling modules")
    for name in modules:
        if (not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,63}\.orp", name)
                or name.lower() in names or Path(name).is_reserved()
                or re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])\.orp", name)):
            raise ValueError("Invalid or duplicate module filename")
        names.add(name.lower())
    if sum(len(s.encode()) for s in (program, *modules.values())) > 65536:
        raise ValueError("Source bundle exceeds 65536 bytes")


def environment(lean):
    env = {k:v for k,v in os.environ.items()
           if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG"}}
    env["PATH"] = lean or os.defpath
    return env


def tool_version(lean):
    if not lean:
        return None
    path = Path(lean)
    suffix = ".exe" if os.name == "nt" else ""
    if not (path / ("lake"+suffix)).is_file():
        raise ValueError("Missing lake")
    proc = subprocess.run([str(path / ("lean"+suffix)), "--version"], env=environment(lean),
                          capture_output=True, check=True, timeout=15)
    version = proc.stdout.decode().strip()
    if not version.startswith("Lean (version 4.19.0,"):
        raise ValueError("Expected Lean 4.19.0")
    return version


class Bridge:
    def __init__(self, config):
        self.root = config.resolve().parent
        self.cfg = json.loads(config.read_bytes())
        self.archive = self.root / "snapshot.zip"
        self.task = self.root / "task.json"
        self.runs = self.root / "runs"
        self.pin = self.cfg.get("core", PIN)
        self.lean = self.cfg.get("lean_bin")
        self.family = self.cfg.get("mode")=="family"
        self.inputs = {}
        self.verify()

    def verify(self):
        for path in (self.archive, self.task):
            if digest(path.read_bytes()) != self.cfg[path.name]:
                raise ValueError("Host input changed: " + path.name)
        if self.family:
            hashes = json.loads(self.task.read_bytes())
            keys = DECLARATIONS + (("data",) if "data" in hashes else ())
            if self.pin!=PIN or set(hashes)!=set(keys):
                raise ValueError("Invalid family manifest")
            for name in keys:
                content = (self.root/(name+".json")).read_bytes()
                if digest(content)!=hashes[name]:
                    raise ValueError("Host input changed: "+name)
                self.inputs[name] = content
            if json.loads(self.inputs["contract"]).get("scope")!="family":
                raise ValueError("Expected family contract")
        with zipfile.ZipFile(self.archive) as src:
            if self.pin not in PINS or src.comment.decode() != self.pin:
                raise ValueError("Unsupported ORProof revision")

    def read(self, key):
        self.verify()
        if not re.fullmatch("[0-9a-f]{32}", key):
            raise ValueError("Invalid run ID")
        folder = self.runs / key
        def load(name):
            path = folder / name
            if not path.resolve().is_relative_to(self.root / "runs" / key):
                raise ValueError("Invalid evidence path")
            return path.read_bytes()
        raw = load("receipt.json")
        if digest(raw) != load("receipt.sha256").decode():
            raise ValueError("Changed receipt")
        receipt = json.loads(raw)
        if (receipt["id"] != key or receipt["task_sha256"] != self.cfg["task.json"]
                or receipt["core"] != self.pin):
            raise ValueError("Run identity mismatch")
        files = receipt["files"]
        for name, expected in files.items():
            if digest(load(name)) != expected:
                raise ValueError("Changed run file: " + name)
        data = dict(receipt=receipt, program=load("candidate.orp").decode(),
                    modules={k:load(k).decode() for k in files if k.endswith(".orp") and k!="candidate.orp"})
        for name in ("feedback","report"):
            path = "evidence/" + name + ".json"
            if path in files:
                data[name] = json.loads(load(path))
        return data

    def replay(self, key):
        old = self.read(key)
        r = old["receipt"]
        if r["transport"] != "completed":
            raise ValueError("Only completed CLI actions can be replayed")
        return self.execute(r["action"], old["program"], key, old["modules"], r["previous"], key)

    def execute(self, action, program, parent=None, modules=None, previous=None, replay_id=None):
        modules = modules or {}
        validate(program, modules)
        if action not in EXPECTED:
            raise ValueError("Unsupported action")
        self.verify()
        if self.family and action=="run" and "data" not in self.inputs:
            raise ValueError("A family run requires host-supplied --data")
        if parent is not None:
            self.read(parent)
        if previous is not None:
            prior = self.read(previous)["receipt"]
            if prior["transport"] != "completed" or "evidence/ir.json" not in prior["files"]:
                raise ValueError("Missing valid previous IR")
        if replay_id is not None:
            self.read(replay_id)
        key = uuid.uuid4().hex
        folder = self.runs / key
        folder.mkdir(parents=True)
        source = folder / "candidate.orp"
        source.write_bytes(program.encode())
        for name, text in modules.items():
            (folder / name).write_bytes(text.encode())
        task = folder / "task.json"
        task.write_bytes(self.task.read_bytes())
        for name, content in self.inputs.items():
            (folder/(name+".json")).write_bytes(content)
        result = dict(id=key, parent=parent, previous=previous, replay_of=replay_id, action=action,
                      core=self.pin, task_sha256=digest(task.read_bytes()), source_sha256=digest(source.read_bytes()),
                      scope=("program family" if action!="run" else "sample instance") if self.family else "fixed instance",
                      started=time.time(), transport="unrecognized", exit_code=None)
        try:
            if action == "prove" and not self.lean:
                result.update(transport="unavailable", reason="Lean not configured")
            else:
                self.invoke(folder, result)
        except subprocess.TimeoutExpired:
            result.update(transport="timeout")
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            result.update(transport="environment_error", reason=str(exc))
        result["elapsed_s"] = round(time.time()-result["started"],3)
        result["files"] = {p.relative_to(folder).as_posix():digest(p.read_bytes())
                           for p in folder.rglob("*") if p.is_file()}
        save(folder / "receipt.json", result)
        (folder / "receipt.sha256").write_bytes(digest((folder / "receipt.json").read_bytes()).encode())
        return result

    def invoke(self, folder, result):
        action = result["action"]
        targets = FAMILY_TARGETS if self.family else TARGETS
        env = environment(self.lean)
        env["ORPROOF_BASELINE"] = BASELINES[self.pin]
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            with zipfile.ZipFile(self.archive) as src:
                src.extractall(tmp)
            if action == "prove":
                result["lean"] = tool_version(self.lean)
                with (folder / "build.log").open("wb") as log:
                    subprocess.run([str(Path(self.lean)/("lake.exe" if os.name=="nt" else "lake")), "build", *targets], cwd=Path(tmp)/"formal", env=env,
                                   stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   check=True, timeout=150)
            cmd = [sys.executable, "-E", "-s", "-B", "-X", "utf8", "-m", "orproof", action,
                   "--program", str(folder/"candidate.orp"),
                   "--output", str(folder/"evidence")]
            if self.family:
                for name in self.inputs:
                    cmd.extend(["--"+name, str(folder/(name+".json"))])
            else:
                cmd.extend(["--task", str(folder/"task.json")])
            for field, flag in (("previous","--previous"), ("replay_of","--replay")):
                if result[field]:
                    cmd.extend([flag, str(self.runs/result[field]/"evidence")])
            proc = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=180 if action=="prove" else 60,
                                  stdin=subprocess.DEVNULL, env=env)
        (folder/"stdout").write_bytes(proc.stdout)
        (folder/"stderr").write_bytes(proc.stderr)
        result["exit_code"] = proc.returncode
        try:
            cli = json.loads(proc.stdout)
        except (ValueError, RecursionError):
            return
        if not isinstance(cli,dict):
            return
        result["cli"] = cli
        if proc.returncode == 2 and cli.get("status") == "open":
            result["transport"] = "open"
            return
        path = folder/"evidence/report.json"
        if proc.returncode or not path.is_file():
            return
        report = json.loads(path.read_bytes())
        if (not all(cli.get(k) and cli[k]==report.get(k) for k in ("revision","task","status"))
                or report.get("inventory") != INVENTORIES[self.pin]
                or report.get("action") != action):
            return
        if self.family:
            hashes = {k:digest(v) for k,v in self.inputs.items()}
            if not family_result(path.parent,cli,report,action,hashes):
                return
            result.update(family=report.get("family"),backend=report.get("backend"),
                          math_audit=report.get("math_audit"), native_refinement=report.get("native_refinement"))
        elif (report.get("input") != result["task_sha256"] or cli.get("status")!=EXPECTED[action]
              or (action=="prove" and report.get("audit")!="accepted")):
            return
        if result["previous"] and report.get("parent") != self.read(result["previous"])["receipt"]["cli"]["revision"]:
            return
        if result["replay_of"]:
            old = self.read(result["replay_of"])
            if old["report"] != report:
                return
            result["replay_matched"] = True
        if self.family and action=="prove":
            proof = json.loads((path.parent/"family.json").read_bytes())
            result["boundary"] = proof.get("boundary")
            result["program_theorem"] = proof["program_theorem"]
        result.update(transport="completed", audit=report.get("audit"))

    def history(self, limit=20):
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be 1..100")
        rows = []
        paths = sorted(self.runs.glob("*/receipt.json"),key=lambda p:p.stat().st_mtime,reverse=True)
        for path in paths[:limit]:
            key = path.parent.name
            try:
                r = self.read(key)["receipt"]
                rows.append({k:r.get(k) for k in ("id","action","transport","parent","previous","replay_of","started")})
            except (ValueError, OSError, KeyError):
                rows.append(dict(id=key,transport="damaged"))
        return rows

    def summary(self, key):
        data = self.read(key)
        receipt = data["receipt"]
        report = data.get("report",{})
        return dict(id=key, action=receipt["action"], transport=receipt["transport"],
                    scope=receipt.get("scope"), boundary=receipt.get("boundary"), family=report.get("family"), backend=report.get("backend"),
                    witnesses=data.get("feedback",{}).get("witnesses",[]),
                    native_refinement=report.get("native_refinement"), cli=receipt.get("cli"), audit=report.get("audit"), changed=report.get("changed"),
                    declarations=report.get("declaration_changes"), issue=report.get("issue"),
                    diagnostics=data.get("feedback",{}).get("diagnostics"), reason=receipt.get("reason"))


def main():
    from mcp.server.fastmcp import FastMCP
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    bridge = Bridge(parser.parse_args().config)
    server = FastMCP("orproof")

    @server.tool()
    def inspect_task() -> dict:
        """Get the host task or family declarations, optional public example and host capability information."""
        bridge.verify()
        task = ({k:json.loads(v) for k,v in bridge.inputs.items()} if bridge.family
                else json.loads(bridge.task.read_bytes()))
        actions = ["check"]
        if not bridge.family or "data" in bridge.inputs:
            actions.append("run")
        if bridge.lean:
            actions.append("prove")
        return dict(task=task, core=bridge.pin, mode="family" if bridge.family else "fixed",
                    lean=bridge.cfg.get("lean_version"), example=bridge.cfg.get("example"),
                    actions=actions)

    @server.tool()
    def check(program: str, parent: str | None = None, modules: dict[str,str] | None = None,
              previous: str | None = None) -> dict:
        """Lower .orp source and optional sibling modules. Previous supplies a core IR baseline."""
        return bridge.execute("check",program,parent,modules,previous)

    @server.tool()
    def run(program: str, parent: str | None = None, modules: dict[str,str] | None = None,
            previous: str | None = None) -> dict:
        """Execute the configured instance or family sample. Execution does not establish optimality."""
        return bridge.execute("run",program,parent,modules,previous)

    @server.tool()
    def prove(program: str, parent: str | None = None, modules: dict[str,str] | None = None,
              previous: str | None = None) -> dict:
        """Build Lean dependencies and ask ORProof to verify the fixed instance or family contract."""
        return bridge.execute("prove",program,parent,modules,previous)

    @server.tool()
    def replay(run_id: str) -> dict:
        """Rebuild a completed action with the core --replay check in a fresh directory."""
        return bridge.replay(run_id)

    @server.tool()
    def read_run(run_id: str) -> dict:
        """Retrieve source, all sibling modules, receipt, report and feedback."""
        return bridge.read(run_id)

    @server.tool()
    def get_obligations(run_id: str) -> dict:
        """Return original feedback goals, including dependencies, status and source if present."""
        data = bridge.read(run_id)
        return dict(available="goals" in data.get("feedback",{}),
                    goals=data.get("feedback",{}).get("goals"), transport=data["receipt"]["transport"])

    @server.tool()
    def get_diagnostics(run_id: str) -> dict:
        """Inspect CLI issues, core changes, proof diagnostics and execution status."""
        return bridge.summary(run_id)

    @server.tool()
    def compare_runs(left: str, right: str) -> dict:
        """Show the recorded results of two candidates side by side."""
        return dict(left=bridge.summary(left),right=bridge.summary(right))

    @server.tool()
    def list_runs(limit: int = 20) -> dict:
        """Resume this project from its latest receipts, including failures."""
        return dict(core=bridge.pin, task_sha256=bridge.cfg["task.json"], runs=bridge.history(limit))

    @server.tool()
    def project_notes(run_id: str, note: str | None = None) -> dict:
        """Read notes or append one research note to an existing run. Notes are not evidence."""
        bridge.read(run_id)
        folder = bridge.root / "notes" / run_id
        if note is not None:
            if not note.strip() or len(note.encode())>4096:
                raise ValueError("Provide 1..4096 bytes")
            folder.mkdir(parents=True,exist_ok=True)
            save(folder / (uuid.uuid4().hex+".json"), dict(time=time.time(),text=note))
        return dict(notes=sorted([json.loads(p.read_bytes()) for p in folder.glob("*.json")],key=lambda n:n["time"]))


    server.run(transport="stdio")


if __name__ == "__main__":
    main()
