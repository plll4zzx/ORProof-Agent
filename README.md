# ORProof Agent

> Written 2026-12-26
>
> Scope · Local preview 0.7.0-preview.1 for fixed instances and program families.

[中文说明](README.zh-CN.md) · [ORProof](https://github.com/plll4zzx/ORProof) · [Skill](plugin/skills/orproof/SKILL.md) · [Verification notes](RESULTS.md)

Use a local agent to inspect an optimization task, edit an algorithm, and ask Lean to check the result. Each attempt gets a new directory. Another session can inspect the original input, compare revisions and replay a successful proof.

The default build fetches [ORProof 64f86e0](https://github.com/plll4zzx/ORProof/tree/64f86e016b1125ecd1ed9acd7a7a68955e11258c) from GitHub. No separate core checkout is required. A newer core commit must pass compatibility checks before it becomes the default.

## 1. Try the local demo

Use Windows, Git and Python 3.11. For the Codex plugin, install a Codex CLI with the plugin command. The first setup downloads Python dependencies and core sources. Run these commands in PowerShell with Python 3.11 on PATH.

```powershell
git clone https://github.com/plll4zzx/ORProof-Agent.git
Set-Location ORProof-Agent
python -B manage.py setup projects/demo
```

This creates a separate Python environment and installs the plugin into a project-local Codex home. In a separate PowerShell window at the repository root, start a session with that configuration. You may need to sign in.

```powershell
$env:CODEX_HOME = (Resolve-Path .sandbox/codex).Path
codex
```

Try “Use ORProof to check and run the example. Show the candidate, open goals and run ID.” The example should return x = 3 and y = 6. Execution alone does not establish optimality.

## 2. Verify a fixed instance

For proofs, supply a directory containing Lean 4.19.0 and Lake. Set the lean variable to the absolute path of the toolchain bin directory.

```powershell
$lean = Read-Host "Lean 4.19.0 bin directory"
python -B manage.py setup projects/proof --lean-bin $lean
```

Restart the isolated session and ask it to prove the example and replay the proof. The expected objective is 12. A verified fixed instance requires completed transport, instance_checked status and an accepted audit. The family remains open. For another problem pass a fixed task JSON file with `--task` when creating a fresh project. Use `--repo` for an existing core checkout.

## 3. Prove a program family

The public family demo maximizes x subject to 0 ≤ x ≤ 7 and 2x ≤ capacity for every natural capacity. A sample with capacity 2 is included. The sample run gives x = 1. It leaves the universal goal open.

```powershell
python -B manage.py setup projects/family --family-demo --lean-bin $lean
```

Restart the isolated session and ask “Check and run the family demo. Prove the original contract, show the trust boundary and replay the proof.” For this demo, expect completed transport, family_checked and program_theorem equal to proved. The typed program theorem covers all enabled actions. Translation uses trusted Python and runtime refinement remains open.

For a custom family, supply the original declarations using the current default core. The contract must have family scope. Add `--data sample.json` for a sample run. Without it the host still allows checking and proving. Keep inputs outside the protected core tree.

```powershell
python -B manage.py setup projects/study --problem problem.json --contract contract.json --analysis analysis.json --lean-bin $lean
```

The adapter preserves the original bytes and checks their ordered hashes against the core IR. Use get_diagnostics to inspect witnesses. An open proof alone does not imply a counterexample.

## 4. Other entry points

- **Skill only.** Copy [the orproof folder](plugin/skills/orproof) to a skill directory for your host. The CLI instructions require an existing compatible ORProof checkout.
- **MCP only.** Run the commands below. Configure your host with the command and arguments in the generated projects/mcp/market/plugins/orproof/.mcp.json file. These paths are specific to this machine.
- **Switch or remove.** Run `python -B manage.py activate projects/demo` or `python -B manage.py remove`. Removing the plugin preserves project evidence.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -B build.py --dest projects/mcp
.venv/Scripts/python.exe -B probe.py projects/mcp/market/plugins/orproof/.mcp.json
```

## 5. Limits and checks

Use trusted local input. The service runs with the host's permissions. All clients of one project share its history and notes. Keep generated configurations, source archives, logs and evidence private. Use a separate project for each task. Receipts detect accidental changes and are not signed attestations.

Run the following in the MCP environment. Smoke tests use the public fixture and generate fresh local receipts. The proof test requires a project built with Lean.

```powershell
.venv/Scripts/python.exe -B -m unittest -v
$cfg = "projects/mcp/market/plugins/orproof/.mcp.json"
.venv/Scripts/python.exe -B smoke.py $cfg
.venv/Scripts/python.exe -B smoke.py $cfg --mode revision
```

The [compatibility workflow](.github/workflows/compatibility.yml) checks the pinned version and reports changes to upstream main. It does not advance the pin or run Lean automatically.

For the family demo, run `python -B family_smoke.py projects/family/market/plugins/orproof/.mcp.json` with the MCP dependencies installed. Add `--proofs` for the Lean theorem, replay and failing guard test. Only the default core pin supports family mode in this preview.
