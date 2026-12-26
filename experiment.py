"""Pre-register an evaluation matrix. No model calls or automatic grading."""
import argparse
import json
from pathlib import Path

from server import Bridge, digest, save

GROUPS = {"A":"CLI", "B":"CLI + Skill", "C":"Skill + MCP", "D":"plugin + handoff"}
LEVELS = ("reproduce", "supply-proof", "design-algorithm", "explore-guarantees")


def freeze(project, dest, model, seconds, calls):
    if not model.strip() or min(seconds,calls)<1:
        raise ValueError("Specify model and positive budgets")
    bridge = Bridge(project/"host.json")
    plugin = project/"market/plugins/orproof"
    files = [project/"server.py", *sorted(p for p in plugin.rglob("*") if p.is_file())]
    plan = dict(core=bridge.pin, archive=bridge.cfg["snapshot.zip"], lean=bridge.cfg["lean_version"],
                model=model, seconds=seconds, calls=calls, groups=GROUPS, levels=LEVELS,
                components={p.relative_to(project).as_posix():digest(p.read_bytes()) for p in files})
    dest.mkdir(parents=True,exist_ok=False)
    save(dest/"plan.json",plan)
    return digest((dest/"plan.json").read_bytes())


def register(dest, expected, task, evaluator):
    plan = dest/"plan.json"
    if digest(plan.read_bytes())!=expected or not evaluator.strip():
        raise ValueError("Expected independent plan digest and evaluator")
    raw = task.read_bytes()
    if not isinstance(json.loads(raw),dict):
        raise ValueError("Task must be a JSON object")
    identity = digest(raw)
    rows = [dict(case=f"{group}-{level}",group=group,level=level,status="pending",
                 calls=None,seconds=None,first_failure=None,interventions=None,
                 revision=None,evidence=None,replay=None)
            for group in GROUPS for level in LEVELS]
    save(dest/(identity+".json"),dict(evaluator=evaluator,plan=expected,task=identity,attempts=rows))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    modes=p.add_subparsers(dest="action",required=True)
    f=modes.add_parser("freeze")
    f.add_argument("project",type=Path)
    f.add_argument("dest",type=Path)
    f.add_argument("--model",required=True)
    f.add_argument("--seconds",type=int,required=True)
    f.add_argument("--calls",type=int,required=True)
    r=modes.add_parser("register")
    r.add_argument("dest",type=Path)
    r.add_argument("task",type=Path)
    r.add_argument("--expect",required=True)
    r.add_argument("--evaluator",required=True)
    a=p.parse_args()
    if a.action=="freeze":
        print(freeze(a.project,a.dest,a.model,a.seconds,a.calls))
    else:
        register(a.dest,a.expect,a.task,a.evaluator)
