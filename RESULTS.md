# ORProof Agent 0.7.0-preview.1 程序族接入记录

> 写作日期：2026-12-26
>
> 范围：Windows、Python 3.11、Lean 4.19.0、[ORProof 64f86e0](https://github.com/plll4zzx/ORProof/commit/64f86e016b1125ecd1ed9acd7a7a68955e11258c)。历史固定实例结果见[上一版](RESULTS-0.6.md)。

## 1. 一个任务的三种结论

使用公开的 step_capacity 问题、family_optimal 契约、increments 分析声明与 quantified.orp。目标是对每个自然数容量 c，在 0 ≤ x ≤ 7 和 2x ≤ c 下最大化整数 x。

- 执行样本 c = 2 得到 x = 1。运行记录 36381766f6ff42148e348270c02f0737 中的 family 仍为 open。
- 通过隔离 Codex 安装的配置调用 MCP。Lean 程序族核验 feccf02da7ab4908a0347d2f5cdf68d8 返回 family_checked，原生重放 3ece6ef66b9f4de5a8d26e7c75d0da03 一致。核心的 paths 后端报告程序定理已证，覆盖所有允许动作。
- 原始报告标明翻译依赖 trusted_python，runtime_refinement 与 native_refinement 仍为 open。不得把定理扩大到实际执行器与形式语义的一致性。

在单独的项目中传入三份原始声明且不提供样本。实例运行被拒绝，证明 10c9dfc4eef24c35a96af319af041d03 仍通过。两个项目的核心任务身份相同，修订身份不同。运行编号用于定位本机原始记录，未随代码分发。

## 2. 失败与对照

首次直接 CLI 试验把样本放在受保护的核心副本内，核心拒绝了清单漂移。移出样本后，在新目录重新核验。插件将问题、契约、分析和可选数据保留在项目目录内，并核对核心 IR 中按顺序记录的输入摘要。

公开错误对照 guard.orp 在容量为 2 时要求增量至少为 2，却没有满足条件的动作。第 7 行返回 E_NO_ACTION。证明保持 open，插件拒绝将其作为已完成的运行重放。此处有具体执行见证，不能把其他未证目标一概视为反例。

## 3. 复验范围

17 项单元测试、原固定实例基本回归、程序族样本和证明测试分别运行。复验命令见[中文指南](README.zh-CN.md)。云端流程覆盖固定实例、修订及程序族样本，Lean 证明在本地执行。尚未评估其他核心提交的程序族适配、所有证明后端、独立未见题及跨平台隔离。
