# ORProof Agent 0.5.0-preview.1 本地预览验收记录

> 写作日期：2026-12-26
>
> 范围：Windows、Python 3.11.18、Lean 4.19.0、MCP SDK 1.30.0。对应[实施方案](PLAN.md)和[复验说明](README.md)。

## 1. 结论

两个固定版本在同一公开实例上都返回 x = 3、y = 6、目标值 12。证明报告为 instance_checked，审计为 accepted，程序族状态仍为 open。两次证明都在各自版本的新目录中使用核心 --replay 重建通过。未进行跨版本替换。

### 1.1 里程碑

Table 1-1-1. 本轮结果。

| 阶段 | 结果 | 证据 |
| --- | --- | --- |
| M0 适配 | 两个指定快照通过 | 归档版本核对、独立环境、未知版本拒绝 |
| M1 证明 | 公开固定实例通过 | 直接 CLI、MCP、原生重放、篡改拒绝 |
| M2 项目 | 公开多文件候选通过 | Support.orp 的 spare 发生变化，核心标记 declarations 和 modules |
| M3 实验 | 公开预实验完成，独立评估待验 | CLI 与 MCP 输出一致，登记程序保留 16 个待验条件 |
| M4 分发 | 本机通过 | 干净虚拟环境安装，卸载、切回旧快照、恢复新版 |

### 1.2 证据定位

Table 1-2-1. 本机运行 id，按项目目录下的 runs 查找。

| 动作 | alpha，0526a47 | beta，ba55eae |
| --- | --- | --- |
| 单文件检查 | 2541778e21714ddc8d7af9a2638313ac | 7c47cb9052fc433fad39f517dd3d741e |
| 执行 | cd9df86820e443dca18c99096afc193f | dd4b656d629949fb8de9549333db1c84 |
| 错误输入 | 00f4b81ffbcf4c9486deb010d5a388fd | 1c9a1db4520a4066a4f1819dae69070e |
| 证明 | 93ba70046d7e4ca186a4014d48256324 | 774a97a74dbd4dc4a0403791aa392619 |
| 证明重放 | 62b115eab01e48e78eae7761436a1e0e | 9a24da2a79ff4f3699e0a38b094e23a9 |
| 模块初版 | 7179b00439964b8096f8c429e73e6911 | 831b2c2faa314d39b393014032b2d42b |
| 增量检查 | 27d1804188e0489aa9d8c026b8982390 | fdcd6c13c79442139273a9ef40d66542 |
| 增量重放 | 5781a0570847456eb76f412319eccaed | ecd41d261c114ce6986d3aa2dffe5669 |

alpha 使用直接启动的 MCP 配置，beta 使用隔离 Codex 安装缓存内的配置。回退使用与 alpha 同一核心且带新版 Skill 的 fallback 项目。当前隔离环境指向 beta。两个项目均重新启动客户端读取候选和研究笔记。证据与日志保存在本机，未随 Git 发布。

## 2. 失败与拒绝路径

最初直接 prove 缺少 formal/.lake。默认构建之后仍缺 Expected，补建后又缺 StackDecode。原始失败保留在 trial/proof、trial/proof2、trial/proof3。接入层改为每次证明先构建 Expected、StackDecode 和 Semantics。直接正例在 trial/proof4。

原测试把 prove 列为非法动作，接入后该断言失败。改用未开放的 shell 动作测试拒绝路径，并增加未配置 Lean 的证明不可用测试。最终 12 项单元测试通过。Skill 校验和依赖检查通过。

在 projects/control/damaged 副本中将旧报告的 x 增加 1，原件不变。原生重放返回退出码 2、open、replay、report mismatch 和 evidence。详见 projects/control/reject.json。两组 MCP 测试还拒绝了失败运行重放、路径越界及非法模块名称。

## 3. 测量边界

公开 CLI 对照运行 3.563 秒。按 Skill 演示步骤检查 4.484 秒、执行 4.172 秒。alpha 和 beta 的 MCP 证明各耗时 29.22 秒和 36.70 秒，原生证明重放各耗时 29.20 秒和 35.52 秒。首次构建、解压和机器负载均影响耗时，单次观测不能推断性能优劣。

projects/control/comparison.json 记录两版的运行及源码清单身份。没有外部独立保管的基线签收。未开展盲测模型会话、独立未见题验收、跨平台或多用户隔离测试。未评估真实 Agent 的成功率或 Skill 增益。本轮未变动核心验收状态。
