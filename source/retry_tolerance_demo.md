---
title: "retry_tolerance_demo.py 说明"
tags:
  - python
  - demo
  - retry
  - agent
aliases:
  - "重试与容错 Demo 说明"
status: pending
updated: 2026-08-20
---

# retry_tolerance_demo.py 说明

> [!note] 摘要
> 这个 Demo 用一个最多三次的模型调用包装器区分限流、参数错误、超时和用户取消，默认使用零依赖 mock，不访问真实模型服务。

对应小节：[[01-05-重试与容错|第 1 章 · 01-05 重试与容错]]。

## 这个 Demo 演示什么

`call_model_with_retry` 是一个最多三次的模型调用包装器。它把错误先分成三类：

- `429 rate_limit`：请求太频繁，遵守 `Retry-After` 后重试。
- `timeout`：连接、读取或总耗时超时，使用有限的退避重试。
- `400 bad_request`：请求参数错误，属于永久失败，立即返回，不重复发送。

用户取消的优先级最高。取消按钮或客户端断开可以设置 `cancel_event`；如果取消发生在退避等待期间，包装器会停止等待并且不会发起下一次模型调用。

## 运行

在仓库根目录执行：

```bash
python source/retry_tolerance_demo.py --help
python source/retry_tolerance_demo.py
```

默认依次运行四条路径：

1. `429-success`：第一次被限流，等待 `Retry-After` 后第二次成功。
2. `400`：第一次返回参数错误，立即失败，调用次数为 1。
3. `timeout`：连续三次超时，达到上限后失败。
4. `cancel`：第一次限流，在等待下一次尝试时用户取消，不再发起第二次调用。

也可以单独运行一条路径：

```bash
python source/retry_tolerance_demo.py --scenario 429-success
python source/retry_tolerance_demo.py --scenario 400
python source/retry_tolerance_demo.py --scenario timeout
python source/retry_tolerance_demo.py --scenario cancel
```

## 测试

```bash
python -m unittest source/test_retry_tolerance_demo.py
```

测试不访问网络、不需要 API Key，也不依赖真实时间等待。

## 接入真实模型时要注意

真实 SDK 只应作为 `ModelCall` 适配层传入包装器，调用函数需要把供应商异常映射成 `ModelCallError`。不要把 SDK、HTTP 客户端、队列和业务层的重试次数叠加，否则“最多三次”可能变成无法预期的多次调用。

如果请求已经触发了付款、写入、发送消息等副作用，超时后结果可能处于未知状态。此时应使用 `operation_id` 查询状态或执行补偿，不要直接重放副作用请求。
