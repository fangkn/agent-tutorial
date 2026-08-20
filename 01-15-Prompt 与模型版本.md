---
title: "Prompt 与模型版本"
tags:
  - agent
  - tutorial-note
  - stage-1
  - chapter-01
aliases:
  - "第 1 章 · Prompt 与模型版本"
status: pending
updated: 2026-08-20
---

# Prompt 与模型版本

> [!note] 摘要
> 模型、Prompt、参数和工具 schema 都会变化，线上 trace 必须能还原当时使用的完整配置。
>
> 所属章节：[[01-LLM-API与上下文工程|第 1 章 · LLM API 与上下文工程]]


### 学习要点

- 模型、Prompt、参数和工具 schema 都会变化，线上 trace 必须能还原当时使用的完整配置。
- 记录 prompt 版本、模型快照、采样参数、tool/schema 版本和发布原因。
- 每次变更跑同一份冻结评测集，小流量 canary 后保留快速回滚。

### 初学者先这样理解

Agent 的行为版本不只是 Git commit，还包括 Prompt、模型、参数、工具和 schema。任何一项变化，都可能让同一输入得到不同结果。

### 详细讲解

1. 把一次可运行配置视为发布单元：代码版本、prompt_id/version、具体模型 snapshot 或 alias、采样/推理参数、tool schema 和输出 schema 都要能追踪。
2. 离线评测使用冻结数据集比较新旧版本，报告逐样例 win/loss 与关键切片。上线先 shadow 或 canary，观察质量、安全、延迟和成本再扩大流量。
3. 一次实验尽量只改一个主要变量。若模型和 Prompt 同时更换，即使指标上升，也无法判断是谁产生效果，更难在退化时安全回滚。

### 一次调用应记录的行为版本

示例代码 / 请求与返回

```
run_config = {
    "code_sha": "a1b2c3d",
    "prompt": "ticket_router@7",
    "model": settings.model_snapshot,
    "tool_schema": "support_tools@3",
    "output_schema": "ticket@2",
    "eval_baseline": "ticket_eval_v5",
}
```

### 实战经验

- Prompt 存在版本库或 registry，发布记录包含变更原因、评测报告、责任人和兼容范围。
- trace 记录版本 ID 与配置 hash，不必重复存完整敏感 Prompt；需要时可由受控 registry 还原。
- 保留上一套已知良好配置和一键回滚路径，并演练在途会话对旧 schema 的兼容。

### 动手练习

修改一个 Prompt，生成前后评测差异报告和变更记录，再演练一次回滚。

### 常见坑

- 只写“当前 Prompt”，没有机器可追踪版本。
- 同时更换模型和 Prompt，导致退化无法归因。

### 验收标准

任意线上 trace 都能还原完整配置；性能退化能定位到具体变更并回滚。
