# ORProof Agent 0.6.0-preview.1 验收记录

> 写作日期：2026-12-26
>
> 范围：从 GitHub 获取 [ORProof 64f86e0](https://github.com/plll4zzx/ORProof/commit/64f86e016b1125ecd1ed9acd7a7a68955e11258c)，在 Windows、Python 3.11、Lean 4.19.0 下验证固定整数实例。

## 1. 结果

公开演示得到 x = 3、y = 6、目标值 12。Lean 实例审计为 accepted，family 仍为 open。直接 CLI、Skill 演示命令与 MCP 给出了相同的任务、修订和执行结果。插件在隔离 Codex 环境安装并通过工具探测。

- 证明 554bc4c5fc0d482cacc1d7cae19cd036，原生重放 a9b242db0c0f44d2aefb23a83b2ebce3。
- 多文件初版 cf773a81467f4866b30ad3789fec0c7e，修订 56df1133ed0d419aa8ce896f593abe8e，重放 25f19c20df4f47738c60b45052543392。
- 13 项单元测试与 basic、revision、proof 三组 MCP 测试通过。包含错误源码、非法路径、失败运行重放和跨进程交接。手工更改旧解的副本后，核心在 replay 阶段拒绝报告。

## 2. 首次失败与复核

首轮适配将运行清单摘要与工程基线 ID 比较，导致 CLI 通过而接入层未识别结果。经单独运行 checks.freeze 核对，两者分别对应含准入新增文件的实际清单和基线记录。现已分别固定，并在新目录中执行上述测试。原始失败记录保留在本机。

运行 id 仅用于定位本机记录，未随代码分发。按[复验说明](README.zh-CN.md)可创建新证据。[历史结果](RESULTS-0.5.md)仅适用于当时的版本。尚未完成独立未见题评估、其他操作系统和多用户隔离验收。
