---
title: "DeepSeek Harness 项目拆解"
tags:
  - agent
  - tutorial-note
  - chapter-02
aliases:
  - "DeepSeek Harness 项目拆解｜Agent 学习笔记"
status: pending
updated: 2026-08-21
---

# DeepSeek Harness 项目拆解

STAGE 2 · 小节 03

所属章节：[[02-单Agent工具循环与MCP|第 2 章 · 单 Agent 工具循环与 MCP]]

DeepSeek Harness 不是模型训练项目，也不只是 DeepSeek API SDK，而是面向 Coding Agent 的完整运行时：模型负责概率性的决策，Harness 负责会话、上下文、工具、权限、沙箱、持久化、并发、UI 和扩展。

### 初学者先这样理解

把大模型想成负责判断下一步的驾驶员。DeepSeek Harness 则像整辆车：方向盘和刹车控制动作，仪表盘记录预算与状态，安全系统限制危险操作，行车记录仪保存全部事实，插件接口允许更换发动机、导航和车载设备。

### 详细讲解

1. **它解决的不是“怎样调用一次模型”，而是“怎样可靠地完成一项长任务”。**长任务会遇到模型重试、工具失败、并发结果乱序、用户取消、进程重启、权限不足和上下文过长，Harness 必须为每种情况定义确定行为。
2. **核心执行单位是 Turn 与 Step。**Turn 表示一次用户交互，Step 表示一次逻辑模型请求以及它触发的工具调用；一个 Turn 可以经过多个 Step，直到没有待处理工具结果或后续输入。
3. **Session Log 是系统事实源。**输入、原始模型 chunk、完整 assistant message、tool call、tool result、请求头和生命周期边界依次追加；`deriveMessages()` 再从日志投影模型历史。
4. **LLM Adapter 只处理供应商协议差异。**核心循环依赖统一 GenerateOptions、ContentBlock、StreamChunk、FinishReason 和 LlmFailure；DeepSeek 或其他兼容端点的字段、错误和流式差异留在 Adapter。
5. **Tool Runtime 是带政策的执行管线。**工具先做 schema 和权限校验，再经过 approval、guard、timeout、execute、post-execute、输出校验与结果展示；并发安全工具可以重叠，其他工具形成排他屏障。
6. **可替换能力按 Definition、Provider、Consumer 拆分。**例如文件系统接口、Local/Sandbox Provider 和面向模型的文件工具彼此分离，因此切换到远程执行世界时不需要修改 Loop。
7. **测试必须证明外部世界真的变化。**项目同时使用单测、脚本模型、Session Replay、Keyless Snapshot、真实 API E2E 和浏览器测试；文件修改要重新读取，不能用 Agent 的自述代替证据。

### 一次 Turn 的主执行链

```
用户消息
  → Agent Inbox
  → turn/start
  → agent/pre-step：检查或改写输入
  → 组装 System Prompt、历史与 Tool Schema
  → step/start
  → LLM typed stream
  → assistant/chunk → assistant/message
  → tool/call
  → schema → policy → approval → guard → execute
  → tool/result
  → deriveMessages() 重新投影上下文
  → 如仍有工作则进入下一个 step
  → step/end → turn/end
```

OPEN-SOURCE CASE STUDY

### 从源码学习生产级 Coding Agent

这个项目最值得学习的不是某个框架 API，而是如何把“模型提出建议”与“运行时执行事实”彻底分离，并用插件生命周期、事件日志、类型契约和安全策略把一次长任务变成可恢复的状态机。

定位

Coding Agent Runtime

架构核心

Cordis Plugin Tree

分析快照

47f9438 · 2026-08-14

发布状态

0.1.0-rc.5 · Developer Preview

01

#### 一次 Turn 的源码执行链

先掌握主链，再阅读可选能力；每一步都能在 SessionEvent、Agent Event 或 Tool Pipeline 中找到责任边界。

1. 01 · 输入入队用户消息进入 Agent Inbox；Follow-up、Steer、Inject 使用不同调度语义，但都保留消息来源和稳定 ID。
2. 02 · 打开 Turn先写入 turn/start，再认领输入；即使输入被插件拒绝或为空，日志仍能记录这次尝试。
3. 03 · Pre-step插件可以检查、补充、改写或拒绝本 Step 的消息；低可信工具或网页内容不能被拼接成高优先级指令。
4. 04 · Prompt AssemblySystem Prompt、Persona、Instructions、Skills、临时上下文和可见 Tool Schema 由插件按作用域组装。
5. 05 · 构造请求模型、参数、System Prompt 和 Tool Schema 形成请求头并写日志；历史消息由 Session Log 投影，而不是读取另一份 messages 状态。
6. 06 · Typed StreamingAdapter 输出 block-start、delta、block-end、usage 和 finish；块 index 解决交错流，异常统一转换成结构化失败。
7. 07 · 保存模型事实每个 assistant/chunk 先追加日志，流完成后再保存带稳定 MessageId 的 assistant/message，兼顾实时 UI 和重放。
8. 08 · 调度工具tool-call 使用 CallId；并发安全调用进入有上限的滚动池，排他调用形成屏障，结果即使乱序完成也按模型顺序提交。
9. 09 · 执行政策参数校验、allow/deny/ask、审批、单调 Guard、超时、执行包装、结果后处理和输出校验依次发生。
10. 10 · 记录结果tool/result 保留 call_id、结构化错误和展示元数据；新的模型上下文只能在结果写入后进入下一 Step。
11. 11 · 继续或停止有待处理工具结果或新输入时继续 Step；无欠账、达到预算、被取消或失败时进入稳定结束状态。
12. 12 · 恢复与派生Persistence、Replay、Fork、Transcript、Telemetry、Compaction 和 UI 都消费同一事件流，不各自维护一套真相。

02

#### 学习知识点优先级

P0 先建立可运行骨架，P1 补齐生产能力，P2 再研究大型仓库的高级工程设施。

| 优先级 | 知识点 | 做到什么算学会 |
| --- | --- | --- |
| P0 | Agent 状态机 | 能解释 Turn、Step、Inbox、Follow-up、Steer、Inject、取消和恢复。 |
| P0 | Cordis 插件架构 | 会使用 Context、Service、Inject、Typed Event、Effect 和 Disposer。 |
| P0 | Event Sourcing | 能从追加日志派生模型历史、UI、Replay、Fork 和恢复。 |
| P0 | LLM 流式协议 | 能处理多内容块、推理、并行 Tool Call、Usage、Finish 和错误规范化。 |
| P0 | 工具执行管线 | 会设计 Schema、参数校验、审批、超时、并发、输出验证和展示。 |
| P0 | Provider Adapter | 新增供应商不让专有字段进入核心 Agent。 |
| P1 | Agent 安全 | 理解 fail-closed、一次性授权、工作区策略和进程隔离。 |
| P1 | Capability Seam | 用 Definition、Provider、Consumer 组织可替换能力。 |
| P1 | Context Engineering | 区分 System Prompt、日志消息、Skills、Instructions 和压缩摘要。 |
| P1 | TypeScript 类型工程 | 掌握判别联合、声明合并、Branded Type、Schema 推导和 assertNever。 |
| P1 | 多智能体 | 理解 Provider 能力协商、Fork、持续 Session、父子授权与取消。 |
| P1 | 工程测试 | 会组合单测、脚本模型、Snapshot、Replay、真实 API E2E 和浏览器测试。 |
| P2 | Host / Client RPC | 理解 Typert 的类型分析、代码生成、Codec 与取消传播。 |
| P2 | 跨语言与原生能力 | 理解 Python SDK、stdio JSON-RPC、Node 打包以及 Landlock、Seatbelt、Windows ACL 抽象。 |

03

#### 12 个核心学习主题

每个主题都同时包含概念、工程约束和可以在源码中验证的行为。

##### 01 · Cordis 与可逆生命周期

Context 按稳定 key 提供服务，插件通过 inject 等待依赖，通过 typed event 协作；工具、Adapter 和监听器都作为 effect 注册并返回 disposer。

- 注册能力时同时设计卸载路径。
- waterfall 用于可拦截中间件；只观察时必须继续 next。
- 热重载后的世界必须与首次加载等价。

##### 02 · Agent Loop 状态机

Loop 不只是 while(tool_calls)，还拥有输入认领、Prompt 组装、Step/Turn 边界、重试、取消、消息插入、停止原因和资源清理。

- Turn 是一次用户交互，Step 是一次逻辑模型请求及工具调用。
- 所有出口进入 completed、failed、blocked、cancelled 等稳定状态。
- 取消不是丢弃 Promise，而是停止新工作并等待已启动工作收敛。

##### 03 · Session Event Sourcing

SessionEvent 是唯一事实源，模型历史通过 deriveMessages() 投影；原始 chunk 保障实时 UI 和字节级重放，完整 message 用于后续模型上下文。

- Model-visible ⇔ Logged。
- 事件序号连续且数据必须是可持久化 JSON。
- 恢复、分叉、压缩和遥测不再拥有平行真相。

##### 04 · Provider-neutral LLM 协议

ContentBlock 区分 text、reasoning、image、tool-call 和 tool-result；StreamChunk 区分块生命周期、增量、usage 与 finish。

- 块 index 关联交错增量。
- CallId 关联调用与结果，不能依赖数组位置。
- Adapter 统一供应商失败、Retry-After、RequestId 和上下文能力。

##### 05 · 工具执行管线

工具定义同时包含模型可见 Schema、宿主执行函数、输出 Schema、并发与超时元数据、纯 UI 投影；发送给模型时只投影白名单字段。

- pre-execute → guard → around execute → post-execute → finalize → result。
- 未知工具、非法参数和策略拒绝都是结构化结果。
- 并发只允许工具显式证明安全，其他情况 fail-closed 为排他。

##### 06 · Capability Seam

完整能力包含 Service Definition、Service Provider 和 Consumer。文件系统、子进程、Shell、Sandbox 和 Subagent 都可以在同一接口后替换实现。

- Provider 变更不要求工具或 Agent Loop 分叉。
- 部署变化通过组合解决，不通过核心代码中的 provider if/else。
- 接口、实现和消费方的失败语义必须一起设计。

##### 07 · Approval、Policy 与 Sandbox

Approval 约束具体动作，Policy 决定允许范围，Sandbox 通过操作系统机制限制实际文件和进程能力，三者不能互相替代。

- read-only、workspace-write、danger-full-access 按调用解析。
- 审批应绑定用户、参数、资源版本、有效期和单次使用。
- 要求隔离但无可用后端时必须失败，不能静默裸跑。

##### 08 · Context Engineering

上下文由 Prompt Section、Tool Schema、Persona、Instructions、Skills、Session Reference 和运行时注入消息组成；来源与可信级别必须保留。

- 稳定行为规则适合 Prompt Section。
- 需要审计和参与恢复的上下文应成为 SessionEvent。
- Compaction 替换模型可见表面，但保留原始追加日志。

##### 09 · TypeScript 类型工程

项目使用判别联合、声明合并和品牌类型表达可扩展但不混淆的事件世界，并用 assertNever 迫使封闭状态的消费者完整处理新增分支。

- SessionId、CallId、MessageId 不能只用裸 string。
- 插件通过声明合并扩展 EventMap 和 ContentBlockMap。
- 不可信边界运行时校验，同进程强类型边界信任 TypeScript。

##### 10 · Typert 与 Host/Client RPC

后端 @Remote/@RemoteScope 方法在构建时被分析，生成前端类型、反射信息、参数与返回值 Codec、调用实现和源码映射。

- 解决前后端类型漂移与运行时校验。
- 取消信号必须跨 RPC 传播。
- 这是高级工程能力，不是理解核心 Loop 的前置条件。

##### 11 · Subagent 生命周期

Subagent 是可选能力而非 Loop 特例；Provider 可以是进程内 Agent、Fork、ACP、Codex、Claude Code 或另一套 DSH Runtime。

- One-shot 拥有一次结果；Continuable 拥有持久 Session 和可恢复 Activation。
- 调用前显式协商输出 Schema、深度、Persona 和 Tool Filter。
- 消息来源用于归因，父子控制权由运行时身份和 lineage 授予。

##### 12 · 测试、分发与真实入口

离线测试精确控制模型输出，真实工具验证业务世界；Session Replay 和 Snapshot 固定外部行为，真实 API E2E 验证供应商，发布产物测试避免源码运行器掩盖问题。

- 只 Mock 模型、网络、时钟等不确定边界。
- 检查文件、命令和持久化状态，不检查 Agent 是否说了“成功”。
- Python SDK、stdio JSON-RPC 和 Node Runtime 打包属于产品分发层。

04

#### 推荐阅读顺序

按依赖关系推进，不要从仓库目录的第一项开始线性阅读。

01

##### 第一阶段 · 核心骨架

- 运行 Web 与 Headless Profile，先形成产品直觉。
- 阅读 docs/architecture.zh.md 与 docs/cordis-primer.zh.md。
- 追踪 packages/core/agent-loop/src/agent.ts，画出 Turn/Step 状态机。

02

##### 第二阶段 · 一次完整运行

- 阅读 llm/llm/src/types.ts，理解 Message、ContentBlock 和 StreamChunk。
- 阅读 core/session/src/types.ts 与 deriveMessages()，理解日志和投影。
- 阅读 core/tools，跟踪一个 tool-call 从 Schema 到 tool/result。

03

##### 第三阶段 · 生产能力

- 研究 Provider Adapter、Approval、Sandbox、Persistence、Compaction、Telemetry、Retry 和 Timeout。
- 使用 --dump-config 查看 Profile、Bundle、Patch 最终组成的插件树。
- 为一个真实故障补离线测试、Replay 和外部状态断言。

04

##### 第四阶段 · 高级扩展

- 最后研究 Subagent、MCP、ACP、LSP、Code Mode 和 Self-modification。
- 需要前后端类型安全时再研究 Typert 和 Web Client。
- 需要产品分发与强隔离时再看 Python Runtime 和 Native Sandbox。

05

#### 建议完成的实战任务

从观察现有运行时到替换能力实现，逐步提高自主性和故障复杂度。

1. 运行 Web 和 Headless 两种 Profile，并比较它们装配的插件。
2. 使用 --dump-config 查看机器真正启动的插件树。
3. 保存一次“读取文件并总结”的完整 SessionEvent JSONL。
4. 实现一个 get_project_info 只读 Tool 和严格输入输出 Schema。
5. 为 Tool 增加超时、结构化错误和纯 UI 展示投影。
6. 实现一个 pre-execute 策略，拒绝工作区外路径。
7. 用 Scripted LLM 返回并行 tool-call，故意让结果乱序完成。
8. 在工具已经写入但响应丢失的场景验证幂等与结果查询。
9. 持久化 Session，重启进程后恢复并继续一个 Turn。
10. 实现一个最小 LLM Adapter，不修改 Agent Loop。
11. 为完整组合增加 Keyless Snapshot，并检查真实外部状态。
12. 最后实现一个可继续对话、可中断和可恢复的子 Agent。

06

#### 最值得借鉴的原则

- 模型可见的数据必须可持久化、可重建。
- 能力注册必须同时具备卸载机制。
- 能力应拆成 Definition、Provider、Consumer。
- 工具调用必须有 Schema、CallId、取消和结构化结果。
- 权限、审批和系统沙箱必须分层。
- 安全能力缺失时默认拒绝，不能静默降级。
- 测试真实世界状态，不相信 Agent 自己报告成功。

07

#### 学到什么程度算掌握

1. 为什么不能只保存一个 messages[]？
2. Turn 和 Step 为什么需要分开？
3. 为什么原始 assistant/chunk 也要记录？
4. 为什么工具结果必须通过 call_id 关联？
5. 为什么超时或取消后还要等待工具达到 quiescence？
6. 怎样新增模型 Provider 而不修改 Agent Loop？
7. 怎样替换本地文件系统为远程 Sandbox Provider？
8. Approval 和 Sandbox 为什么不能合并？
9. 怎样恢复一个执行到一半的 Agent？
10. 怎样证明 Agent 真的完成了任务？

### 实战经验

- 先追踪 `agent-loop → session → llm → tools` 这一条主链，再研究 persistence、sandbox、compaction、subagent、Typert 和 UI；不要从目录数量判断重要性。
- 设计自己的 Harness 时先固定内部事件和错误协议，Provider 专有字段只存在于 Adapter，工具业务错误也要转换成稳定结构。
- 持久化的不只是聊天文本，还应包含请求配置、Prompt/工具 schema 版本、策略版本、调用 ID、结束原因和必要的 replay state。
- 取消采用结构化传播：停止补充新工作、向模型与工具传递 AbortSignal、等待已启动工作达到 quiescence，然后写入确定的 cancelled/aborted 事件。
- 先用三工具最小 Harness 建立基线；每增加自动重试、并行执行、热重载或持续 Subagent，都补故障注入和恢复测试。

### 动手练习

运行一次“读取项目文件并总结”的任务，保存完整 SessionEvent；画出 turn/step、模型 chunk、tool call/result 的关系，再实现一个只读 Tool 插件和一个 pre-execute 拒绝策略。

### 常见坑

- 把仓库从第一个 package 开始线性阅读，尚未理解核心执行链就陷入 Web、Native、Typert 或生成代码细节。
- 照抄插件数量和复杂度，却没有先证明自己的应用需要热卸载、远程 Provider、持续 Subagent 或跨语言分发。
- 把 Approval 当作操作系统隔离，或者把 Prompt 中的“禁止写入”当作真实权限控制。
- 死记 Developer Preview 的类名和配置字段，而没有掌握事件日志、能力缝隙、取消和故障恢复等稳定思想。

### 验收标准

能够从源码解释一次 Turn 的完整路径；能说明为什么模型可见数据必须写日志、为什么 tool result 依赖 call_id、为什么取消后仍要等待资源静止；能在不修改 Agent Loop 的前提下新增 Tool 或 Provider，并用离线脚本模型和真实工具验证结果。

## 参考资料

- [[02-单Agent工具循环与MCP|第 2 章 · 单 Agent 工具循环与 MCP]]
