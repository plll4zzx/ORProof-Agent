"""Public preflight. This exercises interfaces, not autonomous model performance."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from server import Bridge, digest, save

BASE = Path(__file__).resolve().parent


def direct(project, out):
    bridge = Bridge(project / "host.json")
    skill = (project/"market/plugins/orproof/skills/orproof/SKILL.md").read_bytes()
    commands = [line.split() for line in skill.decode().splitlines() if line.startswith("python -B -m orproof ")]
    expected = ["--program","examples/p7/audit/dynamic.orp","--task","examples/p7/audit/residual.json"]
    if len(commands)!=2 or any(c[5:9]!=expected for c in commands) or [c[4] for c in commands]!=["check","run"]:
        raise ValueError("Skill demo no longer matches the public control")
    out.mkdir(parents=True,exist_ok=False)
    rows = []
    with tempfile.TemporaryDirectory(dir=project) as tmp:
        with zipfile.ZipFile(bridge.archive) as archive:
            archive.extractall(tmp)
        def cli(label, action, extra=()):
            dest = out / label
            cmd = [sys.executable,"-B","-X","utf8","-m","orproof",action,*expected,"--output",str(dest),*extra]
            start = time.monotonic()
            p = subprocess.run(cmd,cwd=tmp,capture_output=True,timeout=90)
            (out/(label+".stdout")).write_bytes(p.stdout)
            (out/(label+".stderr")).write_bytes(p.stderr)
            report = json.loads(p.stdout)
            row = dict(label=label,seconds=round(time.monotonic()-start,3),exit=p.returncode,report=report)
            rows.append(row)
            save(out/(label+".json"),row)
            print(label,report["status"],row["seconds"],flush=True)
            return report
        a = cli("A","run")
        b0 = cli("B-check",commands[0][4])
        b = cli("B-run",commands[1][4])
        assert a["status"]==b["status"]=="executed" and b0["status"]=="lowered"
        assert a["revision"]==b["revision"]==b0["revision"]
        assert a["output"]==b["output"] and a["task"]==b["task"]
        damaged = out/"damaged"
        shutil.copytree(out/"A",damaged)
        path = damaged/"report.json"
        report = json.loads(path.read_bytes())
        report["output"]["point"]["x"] += 1
        path.write_text(json.dumps(report),encoding="utf8")
        bad = cli("reject","run",["--replay",str(damaged)])
        assert bad["status"]=="open" and bad["issue"]["stage"]=="replay" and rows[-1]["exit"]!=0,bad
    save(out/"preflight.json",dict(core=bridge.pin,skill_sha256=digest(skill),rows=rows))


def compare(out, projects):
    a = json.loads((out/"A.json").read_bytes())["report"]
    summary = []
    for project in projects:
        bridge = Bridge(project/"host.json")
        runs = [bridge.read(row["id"]) for row in bridge.history(100)]
        completed = [x for x in runs if x["receipt"]["transport"]=="completed"]
        run = next(x for x in completed if x["receipt"]["action"]=="run")
        assert all(run["report"][k]==a[k] for k in ("task","output","revision","status","family"))
        proof = next(x for x in completed if x["receipt"]["action"]=="prove" and x["receipt"].get("replay_matched"))
        assert proof["report"]["audit"]=="accepted" and proof["report"]["objective"]==12
        revision = next(x for x in completed if x["receipt"]["previous"] and x["receipt"].get("replay_matched"))
        assert any(d["name"]=="spare" and d["change"]=="changed" for d in revision["report"]["declaration_changes"])
        summary.append(dict(core=bridge.pin, inventory=proof["report"]["inventory"],
                            runs=[{k:x["receipt"].get(k) for k in ("id","action","transport","elapsed_s","replay_of","previous")}
                                  for x in runs]))
    save(out/"comparison.json",summary)
    print("Public controls matched:",len(projects))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=("direct","compare"))
    parser.add_argument("out",type=Path)
    parser.add_argument("projects",type=Path,nargs="+")
    args = parser.parse_args()
    if args.action=="direct":
        direct(args.projects[0].resolve(),args.out.resolve())
    else:
        compare(args.out.resolve(),args.projects)
