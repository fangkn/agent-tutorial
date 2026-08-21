---
title: "TypeScript / JavaScript 基础（可选）"
tags:
  - agent
  - tutorial-note
  - chapter-00
aliases:
  - "TypeScript / JavaScript 基础（可选）｜Agent 学习笔记"
status: pending
updated: 2026-08-21
---

# TypeScript / JavaScript 基础（可选）

STAGE 0 · 小节 06

所属阶段：[[agent-learning-plan#问题定义与工程基础|第 0 阶段 · 问题定义与工程基础]]

当 Agent 需要浏览器 UI、Node 服务或流式交互时，TypeScript 能用类型约束事件和工具契约。

### 学习要点

- 当 Agent 需要浏览器 UI、Node 服务或流式交互时，TypeScript 能用类型约束事件和工具契约。
- 掌握 Promise/async、模块、联合类型、泛型、类型收窄以及 AbortController。
- 从 JSON Schema 生成或维护共享类型，避免前后端对 tool result 的字段理解不一致。

### 动手练习

写一个消费 SSE 的 TypeScript 客户端，支持增量事件、AbortController 取消和错误状态。

### 常见坑

- 把 any 当作兼容方案。
- 只处理 happy path 的 message 事件。

### 验收标准

tsc 严格模式通过；断流、非法事件与用户取消都有确定行为。

## 参考资料

- [[agent-learning-plan#问题定义与工程基础|第 0 阶段 · 问题定义与工程基础]]
