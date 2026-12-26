"""Operate a single local marketplace in a dedicated Codex home."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import venv

BASE = Path(__file__).resolve().parent
HOME = BASE / ".sandbox" / "codex"
ACTIVE = HOME / "orproof-active.json"


def codex(*args):
    subprocess.run(["codex","plugin",*args],env=dict(os.environ,CODEX_HOME=str(HOME)),check=True)


def remove():
    if ACTIVE.exists():
        codex("remove","orproof@orproof-local")
        codex("marketplace","remove","orproof-local")
        ACTIVE.unlink()


def activate(project):
    market = project / "market"
    if not (market / ".agents/plugins/marketplace.json").is_file():
        raise ValueError("Build the local marketplace first")
    old = Path(json.loads(ACTIVE.read_bytes())) if ACTIVE.exists() else None
    remove()
    registered = installed = False
    try:
        codex("marketplace","add",str(market))
        registered = True
        codex("add","orproof@orproof-local")
        installed = True
        cache = HOME / "plugins/cache/orproof-local/orproof"
        cfg, = cache.glob("*/.mcp.json")
        for name in (".mcp.json","skills/orproof/SKILL.md",".codex-plugin/plugin.json"):
            if (cfg.parent/name).read_bytes() != (market/"plugins/orproof"/name).read_bytes():
                raise ValueError("Installed copy differs from selected build")
        command = json.loads(cfg.read_bytes())["mcpServers"]["orproof"]["command"]
        subprocess.run([command,"-B",str(BASE/"probe.py"),str(cfg)],check=True)
        ACTIVE.write_text(json.dumps(str(project)),encoding="utf8")
        print("Installed config:",cfg)
    except Exception:
        if installed:
            codex("remove","orproof@orproof-local")
        if registered:
            codex("marketplace","remove","orproof-local")
        if old and old!=project:
            activate(old)
        raise


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=("setup","activate","remove"))
    parser.add_argument("project",nargs="?",type=Path)
    parser.add_argument("--repo",type=Path)
    parser.add_argument("--lean-bin",type=Path)
    parser.add_argument("--task",type=Path)
    parser.add_argument("--core")
    parser.add_argument("--family-demo",action="store_true")
    for name in ("problem","contract","analysis","data"):
        parser.add_argument("--"+name,type=Path)
    args = parser.parse_args()
    HOME.mkdir(parents=True,exist_ok=True)
    if args.action=="remove":
        remove()
        sys.exit()
    if not args.project:
        parser.error("Choose a project directory")
    project = args.project.resolve()
    if args.action=="setup":
        if sys.version_info[:2] != (3,11):
            parser.error("Use Python 3.11")
        if project.exists():
            parser.error("Choose a fresh project directory")
        env = BASE / ".sandbox" / "venv"
        python = env / ("Scripts/python.exe" if os.name=="nt" else "bin/python")
        if not python.exists():
            venv.create(env,with_pip=True)
        subprocess.run([str(python),"-m","pip","install","--disable-pip-version-check",
                        "-r",str(BASE/"requirements.txt")],check=True)
        cmd = [str(python),"-B",str(BASE/"build.py"),*([str(args.repo)] if args.repo else []),"--dest",str(project)]
        for option,value in (("--task",args.task),("--core",args.core),("--lean-bin",args.lean_bin)):
            if value:
                cmd.extend([option,str(value)])
        if args.family_demo:
            cmd.append("--family-demo")
        for name in ("problem","contract","analysis","data"):
            if getattr(args,name):
                cmd.extend(["--"+name,str(getattr(args,name))])
        subprocess.run(cmd,check=True)
    activate(project)
