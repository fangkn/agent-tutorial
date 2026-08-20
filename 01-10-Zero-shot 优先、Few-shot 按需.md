---
title: "Zero-shot 优先、Few-shot 按需"
tags:
  - agent
  - tutorial-note
  - stage-1
  - chapter-01
aliases:
  - "第 1 章 · Zero-shot 优先、Few-shot 按需"
status: pending
updated: 2026-08-20
---

# Zero-shot 优先、Few-shot 按需

> [!note] 摘要
> 先用清晰规则建立 zero-shot 基线，只有评测证明有净收益时才增加示例。
>
> 所属章节：[[01-LLM-API与上下文工程|第 1 章 · LLM API 与上下文工程]]


### 学习要点

- 先用清晰规则建立 zero-shot 基线，只有评测证明有净收益时才增加示例。
- Zero-shot 没有示例，Few-shot 使用少量输入→输出示范；示例会占 token 并改变模型的输出分布。
- 示例应使用真实 schema、覆盖边界、不含秘密，并与生产标签完全一致。

### 初学者先这样理解

Zero-shot 是只给规则让模型作答；Few-shot 是再给几份示范。示范像带教案例，能说明边界，也可能让模型机械模仿其中的偏差。

### 详细讲解

1. 先写清标签定义和输出 schema，建立 zero-shot 基线。若错误集中在几个难以文字描述的边界，再有针对性地加入少量示例。
2. 示例不是越多越好。它们占用 token、增加延迟，并可能把示例中的人名、风格或偶然模式带到新答案里。
3. 比较方案时使用同一冻结评测集，至少记录总体准确率、关键切片、输入 token、p95 延迟和单任务成本。只看几个成功例子无法证明收益。

### 用数据决定是否保留示例

示例代码 / 请求与返回

```
variants = ["zero_shot", "two_shot", "five_shot"]
for variant in variants:
    report = evaluate(
        prompt=load_prompt(variant),
        dataset="ticket_eval_v3",
        metrics=["accuracy", "input_tokens", "p95_ms"],
    )
    print(variant, report)
```

### 实战经验

- 优先选择能区分相邻类别的边界示例，而不是重复最简单的标准答案。
- 示例必须与当前 schema 和标签定义同步；版本升级时把示例纳入 contract test。
- 定期做消融测试：移除某个示例后指标不变，就删除它以节省上下文。

### 动手练习

对同一个分类任务比较 zero-shot、2-shot 和 5-shot，记录准确率、失败切片、token 和延迟。

### 常见坑

- 用示例掩盖标签定义不清。
- 示例格式和生产 schema 不一致，导致模型学到错误契约。

### 验收标准

只有评测净收益明确时才保留示例；成本和失败切片没有不可接受的恶化。

**11 · p1-10**
