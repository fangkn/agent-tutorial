---
title: "工具 schema"
tags:
  - agent
  - tutorial-note
  - chapter-02
aliases:
  - "工具 schema｜Agent 学习笔记"
status: pending
updated: 2026-08-21
---

# 工具 schema

STAGE 2 · 小节 04

所属章节：[[02-单Agent工具循环与MCP|第 2 章 · 单 Agent 工具循环与 MCP]]

工具 schema 是模型与运行时的 API 契约，描述应让模型知道何时调用、参数含义和失败语义。

### 动手练习

为“搜索工单”和“关闭工单”设计 schema，让评审者仅看契约即可区分用途和风险。

### 常见坑

- 参数只有一个自由文本 query 包办所有事。
- 错误返回自然语言，调用方无法判断重试。

### 验收标准

schema 能生成校验器与测试；错误参数在执行前被拒绝。

## 参考资料

- [[02-单Agent工具循环与MCP|第 2 章 · 单 Agent 工具循环与 MCP]]
