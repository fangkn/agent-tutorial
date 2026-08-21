---
title: "Tokenizer 与 token"
tags:
  - agent
  - tutorial-note
  - chapter-00
aliases:
  - "Tokenizer 与 token｜Agent 学习笔记"
status: pending
updated: 2026-08-21
---

# Tokenizer 与 token

STAGE 0 · 小节 15

所属阶段：[[agent-learning-plan#问题定义与工程基础|第 0 阶段 · 问题定义与工程基础]]

模型处理的是 token 序列而不是字符；上下文、输出上限、延迟与费用都受 token 数影响。

### 学习要点

- 模型处理的是 token 序列而不是字符；上下文、输出上限、延迟与费用都受 token 数影响。
- 不同模型 tokenizer 不同，中文、代码和空格的 token 比例也不同；估算必须使用目标模型工具或 API usage。
- 输入上下文 + 最大输出需落在窗口内，并为工具结果、重试和系统指令预留预算。

### 动手练习

对中文、英文和代码各 1KB 文本计 token，比较差异并写一个上下文超限前的预算器。

### 常见坑

- 用字符数固定换算 token。
- 只计算用户输入，忽略系统指令和工具结果。

### 验收标准

预算器能在发送前截断或拒绝，并在响应后记录实际 usage 与估算误差。

## 参考资料

- [[agent-learning-plan#问题定义与工程基础|第 0 阶段 · 问题定义与工程基础]]
