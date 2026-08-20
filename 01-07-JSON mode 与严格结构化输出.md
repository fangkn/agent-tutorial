---
title: "JSON mode 与严格结构化输出"
tags:
  - agent
  - tutorial-note
  - stage-1
  - chapter-01
aliases:
  - "第 1 章 · JSON mode 与严格结构化输出"
status: pending
updated: 2026-08-20
---

# JSON mode 与严格结构化输出

> [!note] 摘要
> 能解析 JSON 只是第一关，严格结构化输出还要满足字段、类型、枚举和额外属性规则。
>
> 所属章节：[[01-LLM-API与上下文工程|第 1 章 · LLM API 与上下文工程]]


### 学习要点

- 能解析 JSON 只是第一关，严格结构化输出还要满足字段、类型、枚举和额外属性规则。
- 优先使用 strict schema 或 function schema，但仍要在服务端检查业务不变量。
- 机器字段和自由文本分开，schema 保持小而可版本化；校验失败不能直接进入副作用逻辑。

### 初学者先这样理解

JSON mode 只保证“像一张能打开的表格”；严格结构化输出才会约束“必须有哪些列、每列是什么类型、能填哪些值”。即便格式正确，业务含义仍要由服务端复核。

### 详细讲解

1. 合法 JSON 只能证明语法能解析，例如 {"age":"很多"} 也是合法 JSON。JSON Schema 还能要求 age 是整数、范围合理、必填字段存在并禁止未知字段。
2. 严格 schema 适合机器消费字段；长篇说明可以放到单独文本字段。schema 越深、分支越多，模型越难稳定生成，也越难演进。
3. 格式约束不能表达全部业务规则。例如 end_time 必须晚于 start_time、用户是否有权限，需要在确定性代码中再次校验。

### 工单分类的最小 Schema

示例代码 / 请求与返回

```
{
  "type": "object",
  "properties": {
    "category": {"enum": ["billing", "technical", "other"]},
    "urgent": {"type": "boolean"}
  },
  "required": ["category", "urgent"],
  "additionalProperties": false
}
```

### 实战经验

- 对象默认使用 additionalProperties: false，枚举值保持短小稳定，并为 schema 建立版本号。
- 把 parse_success、schema_success、business_success 分开统计，才能知道问题出在哪一层。
- schema 变更要同时更新生成端、验证器、消费者、测试与回滚兼容策略。

### 动手练习

让模型输出工单分类对象，主动注入缺字段、错枚举和额外字段，记录每类失败。

### 常见坑

- 看到花括号就认为输出可靠。
- 把业务约束全写在描述里，却没有代码校验。

### 验收标准

解析率、schema 通过率和业务规则通过率可分别统计；非法对象无法触发工具或写操作。

**08 · p1-7**
