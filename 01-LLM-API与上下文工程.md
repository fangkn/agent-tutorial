---
title: "LLM API 与上下文工程"
tags:
  - agent
  - tutorial-note
  - stage-1
aliases:
  - "LLM API 与上下文工程｜Agent 学习笔记"
status: active
updated: 2026-08-20
---

# LLM API 与上下文工程


> [!note] 本章提醒
> 建立稳定的模型调用边界，理解现代响应结构、严格输出、上下文预算、信任层级和版本化评测。

**本章信息**： 15 个知识点 

## 学习要点

- **01 · 鉴权与 SDK 调用**：先把一次模型调用安全地跑通：程序要知道用哪把钥匙、等多久、失败属于哪一类。
- **02 · 输入输出结构**：把模型响应看成一组有类型的事件，而不是一段可以随手截取的字符串。
- **03 · [[01-03-供应商能力矩阵|供应商能力矩阵]]**：兼容同一种 API 形状，不等于不同供应商真的拥有相同能力和语义。
- **04 · 流式输出**：流式输出是一串有顺序的事件；客户端要处理增量、结束、错误和取消四种状态。
- **05 · 重试与容错**：重试只处理可能暂时恢复的失败；先区分错误与副作用风险，再在次数、时间和成本预算内退避重试。
- **06 · 现代状态 API**：服务端状态 API 能简化上下文续接，但业务事实仍须由自己的系统保存；供应商引用要有保留、删除和失效后的恢复方案。
- **07 · JSON mode 与严格结构化输出**：能解析 JSON 只是第一关，严格结构化输出还要满足字段、类型、枚举和额外属性规则。
- **08 · 服务端校验**：模型输出先过解析、结构、业务和权限四层校验；任何一层失败都不能进入副作用路径。
- **09 · 指令设计**：Prompt 不是咒语，而是一份写给模型和运行时共同遵守的任务契约。
- **10 · Zero-shot 优先、Few-shot 按需**：先用清晰规则建立 zero-shot 基线，只有评测证明有净收益时才增加示例。
- **11 · 推理模型提示**：推理模型要有清楚的目标、证据、约束和验收方式；可靠性来自外部验证，而不是展示私有的逐步思维过程。
- **12 · 上下文预算**：上下文工程就是在有限窗口里放入当前决策所需的最小可信信息。
- **13 · 信任边界**：文本看起来像指令，不代表它拥有执行权限；可信度必须由字段、策略和运行时共同决定。
- **14 · 模型选择与路由**：模型选择是任务级的工程决策：不同步骤对质量、结构、速度和成本的要求不同。
- **15 · Prompt 与模型版本**：模型、Prompt、参数和工具 schema 都会变化，线上 trace 必须能还原当时使用的完整配置。

## 本章目录

- [[01-01-鉴权与 SDK 调用|01 鉴权与 SDK 调用]]
- [[01-02-输入输出结构|02 输入输出结构]]
- [[01-03-供应商能力矩阵|03 供应商能力矩阵]]
- [[01-04-流式输出|04 流式输出]]
- [[01-05-重试与容错|05 重试与容错]]
- [[01-06-现代状态 API|06 现代状态 API]]
- [[01-07-JSON mode 与严格结构化输出|07 JSON mode 与严格结构化输出]]
- [[01-08-服务端校验|08 服务端校验]]
- [[01-09-指令设计|09 指令设计]]
- [[01-10-Zero-shot 优先、Few-shot 按需|10 Zero-shot 优先、Few-shot 按需]]
- [[01-11-推理模型提示|11 推理模型提示]]
- [[01-12-上下文预算|12 上下文预算]]
- [[01-13-信任边界|13 信任边界]]
- [[01-14-模型选择与路由|14 模型选择与路由]]
- [[01-15-Prompt 与模型版本|15 Prompt 与模型版本]]

## 本章参考资料

- [OpenAI Responses API 迁移指南](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- [OpenAI Conversation state](https://developers.openai.com/api/docs/guides/conversation-state)
- [OpenAI Streaming responses](https://developers.openai.com/api/docs/guides/streaming-responses)
- [OpenAI Function calling](https://developers.openai.com/api/docs/guides/function-calling)
- [OpenAI Tools](https://developers.openai.com/api/docs/guides/tools)
- [OpenAI Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [OpenAI Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- [OpenAI Prompt engineering](https://developers.openai.com/api/docs/guides/prompt-engineering)
- [OpenAI Reasoning best practices](https://developers.openai.com/api/docs/guides/reasoning-best-practices)
- [OpenAI Error codes](https://developers.openai.com/api/docs/guides/error-codes)
- [Anthropic Messages API](https://platform.claude.com/docs/en/api/messages)
- [Anthropic Tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview)
- [Anthropic Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
- [Anthropic Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [Anthropic Extended thinking](https://platform.claude.com/docs/en/build-with-claude/extended-thinking)
- [Google Gemini Interactions API](https://ai.google.dev/gemini-api/docs/interactions-overview)
- [Google Gemini Tools](https://ai.google.dev/gemini-api/docs/tools)
- [Google Gemini Structured outputs](https://ai.google.dev/gemini-api/docs/structured-output)
- [Google Gemini Context caching](https://ai.google.dev/gemini-api/docs/caching)
- [DeepSeek Tool calls](https://api-docs.deepseek.com/guides/tool_calls)
- [DeepSeek JSON Output](https://api-docs.deepseek.com/guides/json_mode/)
- [DeepSeek Thinking mode](https://api-docs.deepseek.com/guides/thinking_mode)
