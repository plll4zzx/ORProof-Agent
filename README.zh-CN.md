# ORProof Agent 本地预览版 0.7.0-preview.1

> 写作日期：2026-12-26
>
> 范围：Windows 上的固定整数实例、程序族契约、Codex 本地插件、研究用 Skill 和 stdio MCP 服务。

[English](README.md) · [逐步方案与里程碑](PLAN.md) · [验收结果与待验范围](RESULTS.md) · [研究用 Skill](plugin/skills/orproof/SKILL.md)

## 1. 先试一次研究交接

一个构建目录对应一份固定任务、一个核心提交、一组候选与笔记。默认演示以 residual.json 为任务，用 dynamic.orp 求解。已构建的项目可通过管理命令切换。所有示例命令从本项目根目录执行。

在加载插件的新会话中提出「用 ORProof 检查并运行演示算法，核对实例最优性，列出未决目标，保留证明 id」。之后让另一个会话执行「找到最近一次成功证明，核对原问题和候选，原生重放，并解释结论的范围」。

## 2. 安装、切换与回退

### 2.1 一条命令创建独立项目

准备 Python 3.11、Git 和支持 plugin 命令的 Codex CLI。首次安装会下载 Python 依赖和固定版本的 ORProof。以下示例先启用检查与执行。

```powershell
git clone https://github.com/plll4zzx/ORProof-Agent.git
Set-Location ORProof-Agent
$python = "python"
& $python -B manage.py setup projects/demo
```

如需证明，先安装 Lean 4.19.0，再为新目录运行 `python -B manage.py setup projects/proof --lean-bin $lean`。将 $lean 设为含 lean 和 lake 的工具链 bin 目录。已有核心仓库可传入 `--repo` 及其路径。使用 `--task my-task.json` 指定固定任务后，插件不再提供示例答案。构建拒绝覆盖已有项目。

支持以下三个完整提交。默认采用第一版。切换核心时新建项目并传入 `--core` 和完整提交。

- `64f86e016b1125ecd1ed9acd7a7a68955e11258c`
- `0526a4707336fa7ba14fc7b30bc6c33177d49f9c`
- `ba55eae5a19b0f6b9f683b40046cd3ccea994ee6`

### 2.2 隔离宿主

[管理脚本](manage.py) 只配置本仓库的 .sandbox/codex。日常 Codex 和当前会话不会自动加载它。要在单独的 PowerShell 窗口启动这个配置，可执行以下命令。隔离环境可能需要单独登录。

```powershell
$env:CODEX_HOME = (Resolve-Path .sandbox/codex).Path
codex
```

切换、回退和卸载均保留各项目文件。切换前先结束进行中的调用。以下命令是独立操作示例。

```powershell
& $python -B manage.py activate projects/demo
& $python -B manage.py activate projects/proof
& $python -B manage.py remove
```

要只构建文件，可用已安装 requirements.txt 的 Python 执行 `build.py ../ORProof --dest projects/new`。[插件包格式](https://developers.openai.com/plugins/build/plugins) 使用本地市场和绝对启动路径。移动到另一台机器须重建。保留旧项目、解释器和工具链以便复核。

### 2.3 证明一个程序族

演示问题要求对每个自然数容量 capacity，在 0 ≤ x ≤ 7 且 2x ≤ capacity 的条件下最大化整数 x。容量为 2 的样本得到 x = 1。重启隔离会话后，请 Agent 对同一候选分别运行样本、证明原契约、说明信任范围并重放证明。

```powershell
python -B manage.py setup projects/family --family-demo --lean-bin $lean
```

自定义项目使用以下命令，要求契约的 scope 为 family。可追加 `--data sample.json`。没有样本时仍可检查和证明。程序族模式只支持默认核心提交。将输入保存在核心源码树之外。

```powershell
python -B manage.py setup projects/study --problem problem.json --contract contract.json --analysis analysis.json --lean-bin $lean
```

程序族证明要求 transport 为 completed、状态为 family_checked、program_theorem 为 proved。演示定理覆盖全部允许动作。翻译依赖受信的 Python 实现，执行器对应仍为 open。可通过 get_diagnostics 查看失败样本。证明未完成本身不能说明算法错误。

## 3. 使用与可信范围

### 3.1 工具

Table 3-1-1. MCP 接口分工。

| 操作 | 工具 | 核对内容 |
| --- | --- | --- |
| 确认宿主 | inspect_task | 任务、核心、Lean、可用动作 |
| 提交候选 | check、run、prove | 完整入口、同级模块、修订身份 |
| 诊断 | get_obligations、get_diagnostics | 目标、依赖、状态、源码位置 |
| 恢复 | list_runs、read_run | 历史、源码、原始回执和反馈 |
| 比较 | compare_runs | 两个候选及核心报告的变化 |
| 复核 | replay | 原动作在新目录的重建和比较 |
| 交接 | project_notes | 追加或读取与证据分离的笔记 |

parent 记录研究来源。previous 必须指向同项目中有 IR 的成功运行，传给核心的 --previous。没有修改的证明是否复用以实际反馈为准。增量修订仍提交完整源码。程序和最多 31 个同级模块合计不超过 65536 字节。

### 3.2 证据

项目的 runs 子目录按运行 id 保存候选、任务、回执、原始输出和可用证据。notes 存放研究笔记。completed 只表示对应动作完成。固定实例证明要求核心返回 instance_checked 和 audit accepted。family 为 open 时无法据此声称全输入定理。历史回执摘要可检测意外变动，不能替代外部保管的基线。重放只接受同版成功动作。

每次调用在临时目录解压指定版本。检查和执行的 CLI 上限为 60 秒。证明需先为三个固定实例模块构建 Lean 依赖，构建上限 150 秒，证明进程上限 180 秒。外层 MCP 请求配置为 420 秒。上述进程超时不提供进程树隔离。

仅在可信本机环境处理可信输入。服务继承系统权限，项目内历史相互可见，归档中含核心源码及公开样例。正式盲测需另设访问隔离，不能直接开放评测目录。

## 4. 复验

在装有 requirements.txt 的 Python 3.11 环境中运行。此处假定已按上文建立含 Lean 的 proof 项目。smoke.py 使用公开演示项目，真实调用会产生新的运行记录。

```powershell
$cfg = "projects/proof/market/plugins/orproof/.mcp.json"
& $python -B -m unittest -v
& $python -B smoke.py $cfg
& $python -B smoke.py $cfg --mode revision
& $python -B smoke.py $cfg --mode proof
& $python -B preflight.py direct projects/new-control projects/proof
& $python -B preflight.py compare projects/new-control projects/proof
```

[预实验脚本](preflight.py) 对比公开 CLI、Skill 中的演示步骤和两套 MCP 运行记录。它不调用研究模型。[登记脚本](experiment.py) 的 freeze 子命令记录模型、预算和构件摘要，register 子命令要求评估者提供独立保存的计划摘要及题目。每题创建 16 条待验记录。评估者需另行保管原始登记、记录实际尝试并复核，脚本不判定数学正确性或评估独立性。

执行 `python -B family_smoke.py projects/family/market/plugins/orproof/.mcp.json` 可测试样本与重放。加上 `--proofs` 后测试 Lean 证明、重放和错误守卫。请使用装有 MCP 依赖的环境。
