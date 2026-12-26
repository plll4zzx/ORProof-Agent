"""Generate a machine-local Codex marketplace, without changing host settings."""
import argparse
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
args = parser.parse_args()
lean = str(args.lean_bin.resolve()) if args.lean_bin else None
version = tool_version(lean)
root = args.dest.resolve()
root.mkdir(parents=True, exist_ok=False)
archive = root / "snapshot.zip"
import tempfile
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
    task.write_bytes(args.task.read_bytes() if args.task else src.read("examples/p7/audit/residual.json"))
    cfg = {p.name: digest(p.read_bytes()) for p in (archive, task)}
    cfg.update(core=args.core, lean_bin=lean, lean_version=version)
    if not args.task:
        cfg["example"] = src.read("examples/p7/audit/dynamic.orp").decode()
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
