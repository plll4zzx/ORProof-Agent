"""Generate a machine-local Codex marketplace, without changing host settings."""
import argparse
import json
import tempfile
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from server import PIN, PINS, digest, save, tool_version

base = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("repo", nargs="?", type=Path, help="ORProof Git checkout containing pinned commit")
parser.add_argument("--task", type=Path, help="host-selected fixed task JSON")
parser.add_argument("--dest", type=Path, default=base / "local")
parser.add_argument("--core", choices=PINS, default=PIN)
parser.add_argument("--lean-bin", type=Path)
parser.add_argument("--family-demo", action="store_true", help="public capacity family with one sample")
for key in ("problem","contract","analysis","data"):
    parser.add_argument("--"+key,type=Path)
args = parser.parse_args()
parts = {k:getattr(args,k) for k in ("problem","contract","analysis","data") if getattr(args,k)}
if ((parts and not {"problem","contract","analysis"} <= parts.keys())
        or sum(map(bool,(args.task,args.family_demo,parts)))>1):
    parser.error("select --task, --family-demo, or --problem --contract --analysis [--data]")
if (args.family_demo or parts) and args.core != PIN:
    parser.error("family mode requires the current tested snapshot")
lean = str(args.lean_bin.resolve()) if args.lean_bin else None
version = tool_version(lean)
root = args.dest.resolve()
root.mkdir(parents=True, exist_ok=False)
archive = root / "snapshot.zip"
with tempfile.TemporaryDirectory(dir=root) as temp:
    repo = args.repo.resolve() if args.repo else Path(temp)
    if not args.repo:
        subprocess.run(["git","init","--quiet",str(repo)],check=True)
        subprocess.run(["git","-C",str(repo),"fetch","--no-tags","--depth=1",
                        "https://github.com/plll4zzx/ORProof.git",args.core],check=True)
    subprocess.run(["git","-C",str(repo),"archive","--format=zip",
                    "-o",str(archive),args.core],check=True)
with zipfile.ZipFile(archive) as src:
    task = root / "task.json"
    cfg = dict(core=args.core, lean_bin=lean, lean_version=version)
    if args.family_demo or parts:
        raw = ({key:path.read_bytes() for key,path in parts.items()} if parts else {
            "problem":src.read("examples/step_capacity.json"),
            "contract":src.read("examples/contracts/family_optimal.json"),
            "analysis":src.read("examples/analysis/increments.json"),
            "data":b'{"capacity":2}',
        })
        if json.loads(raw["contract"]).get("scope")!="family":
            parser.error("standard declarations require a family contract")
        cfg["mode"] = "family"
        for key, content in raw.items():
            json.loads(content)
            (root/(key+".json")).write_bytes(content)
        save(task,{key:digest(content) for key,content in raw.items()})
        if args.family_demo:
            cfg["example"] = src.read("examples/p7/audit/quantified.orp").decode()
    else:
        task.write_bytes(args.task.read_bytes() if args.task else src.read("examples/p7/audit/residual.json"))
        if not args.task:
            cfg["example"] = src.read("examples/p7/audit/dynamic.orp").decode()
    cfg.update({p.name:digest(p.read_bytes()) for p in (archive,task)})
save(root / "host.json", cfg)
market = root / "market"
plugin = market / "plugins/orproof"
shutil.copytree(base / "plugin", plugin)
shutil.copyfile(base / "server.py", root / "server.py")
save(plugin / ".mcp.json", {"mcpServers": {"orproof": {
    "command": sys.executable,
    "args": ["-I", "-B", str(root / "server.py"), str(root / "host.json")],
    "tool_timeout_sec": 420
}}})
catalog = market / ".agents/plugins/marketplace.json"
catalog.parent.mkdir(parents=True)
save(catalog, {"name":"orproof-local", "interface":{"displayName":"ORProof Local"},
               "plugins":[{"name":"orproof", "source":{"source":"local","path":"./plugins/orproof"},
                           "policy":{"installation":"AVAILABLE","authentication":"ON_INSTALL"},
                           "category":"Productivity"}]})
print(market)
