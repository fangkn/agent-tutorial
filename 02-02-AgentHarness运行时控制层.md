---
title: "Agent Harness：运行时控制层"
tags:
  - agent
  - tutorial-note
  - chapter-02
aliases:
  - "Agent Harness：运行时控制层｜Agent 学习笔记"
status: pending
updated: 2026-08-21
---

# Agent Harness：运行时控制层

STAGE 2 · 小节 02

所属章节：[[02-单Agent工具循环与MCP|第 2 章 · 单 Agent 工具循环与 MCP]]

Harness 是包在模型外面的确定性运行时：模型提出下一步建议，Harness 决定能不能做、怎样执行、何时停止，并保存可追踪的真实状态。

### 初学者先这样理解

把模型想成一个很聪明、但只能提出建议的驾驶员；Harness 是车辆的方向盘、刹车、仪表盘、导航规则和行车记录仪。驾驶员可以说“现在转弯”，但是否允许转、怎样转、有没有超速以及什么时候停车，都由车上的确定性系统负责。

### 详细讲解

1. **先分清三个词。** Agent 是对外完成任务的完整系统；Framework 是可复用的开发库；Harness 是应用把模型、状态、工具和策略装配起来后，真正承接一次运行的控制层。同一个框架可以搭出安全边界完全不同的 Harness。
2. **一次运行从可信输入开始。** Harness 创建 run_id，保存用户、租户、允许工具、预算和配置版本；再按角色与信任级别组装上下文。低可信工具输出或网页内容只能作为数据，不能偷偷升级成系统指令。
3. **模型输出先解析，后执行。** Harness 按 typed item 分流文本和工具调用；用 call_id 关联结果，执行前做 schema、权限、审批和资源版本校验。模型文本中的“我有权限”或“已经执行成功”都不能改变真实业务状态。
4. **运行时拥有停止权。** 每轮扣减步骤、时间、token、成本和重试预算；发现重复动作、状态无变化、用户取消或高风险动作缺少审批时，Harness 必须停止、降级或转人工，而不是继续请求模型碰运气。
5. **可测试性来自依赖可替换。** 将模型和工具都抽象成接口，测试时使用 scripted model 与 fake tools，精确构造非法调用、乱序结果、超时和重复投递；这样无需真实模型也能证明控制逻辑可靠。

### 最小 Harness 的控制骨架

```
async def run_agent(task, ctx):
    state = RunState.start(task, user=ctx.user, budget=ctx.budget)

    while state.budget.can_continue():
        response = await model.respond(state.to_model_input())
        state.record_model_items(response.items)

        if response.final_text and not response.tool_calls:
            return state.complete(response.final_text)

        for call in response.tool_calls:
            spec = registry.require(call.name)
            args = spec.input_schema.validate(call.arguments)
            policy.authorize(ctx, spec, args)
            approval.require_if_needed(ctx, spec, args)

            result = await executor.run(
                spec, args,
                call_id=call.id,
                timeout=state.budget.tool_timeout,
            )
            state.append_tool_result(call.id, result)

    return state.block("budget_exhausted")
```

### 实战经验

- 在 provider adapter 边界把不同供应商响应统一成内部事件，核心 Harness 不出现 provider == openai 之类的分支。
- 策略必须写在代码和配置中：工具 allowlist、审批、预算和停止条件不能只放在 Prompt 里。
- 持久化 run 状态时同时记录 code、Prompt、模型、工具 schema 和策略版本，使失败任务能够重放与审计。
- 先做小而明确的 Harness，再引入框架；每增加自动重试、并行工具或持久化，都用故障注入证明没有扩大副作用风险。

### 动手练习

实现一个最小 Harness：运行天气查询、计算器和发送邮件三个工具；用脚本化模型响应覆盖未知工具、非法参数、超时、重复调用、审批拒绝与预算耗尽。

### 常见坑

- 只把 while 循环改名为 Harness，权限、预算和错误处理仍散落在业务代码里。
- 把业务状态只保存在聊天文本中，模型说“已经完成”就当成真实成功。
- 把框架默认行为当成安全策略，没有显式工具 allowlist、审批绑定和终止状态。

### 验收标准

给定相同的脚本化模型事件和工具结果，状态转换可重复；任何副作用执行前都经过校验与授权；所有路径在预算内进入 completed、failed、blocked 或 cancelled，并能从 trace 还原原因。

## 参考资料

- [[02-单Agent工具循环与MCP|第 2 章 · 单 Agent 工具循环与 MCP]]
