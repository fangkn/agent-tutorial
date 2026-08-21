---
title: stateful_api_demo.py 说明
tags:
  - agent
aliases:
  - 现代状态 API Demo 说明
status: done
create: 2026-08-21
updated: 2026-08-21
---

# stateful_api_demo.py 说明

> [!note] 摘要
> 这个 Demo 用同一个内存模拟供应商，对比两种多轮交互方式：应用每轮发送本地完整历史，或应用保存上一轮响应 ID、正常时只发送新输入。它还模拟旧 ID 失效，展示本地恢复记录为什么不可省略。

## 要点

- 客户端自管历史的第二轮会把前面所有必要项目再次发送给供应商。
- 响应 ID 续接的正常第二轮只发送新输入；供应商依据上一轮响应 ID 找回前面的上下文。
- 响应 ID 是不透明引用，不是业务主键；应用应保存 task_id 和可恢复的本地历史。
- 当供应商找不到旧 ID 时，Demo 停止重试旧 ID，改用本地历史创建新的上下文链。

## 一、怎样运行

这个 Demo 只使用 Python 标准库，不访问网络，也不需要 API Key。

~~~bash
# 在仓库根目录运行两种模式，并模拟旧响应 ID 失效
python3 source/stateful_api_demo.py

# 只看客户端自管历史
python3 source/stateful_api_demo.py --mode client-history

# 只看正常的响应 ID 续接，不模拟失效
python3 source/stateful_api_demo.py --mode previous-response-id --no-simulate-loss

# 运行单元测试
python3 -m unittest source.test_stateful_api_demo -v
~~~

## 二、先看整体流程

~~~text
用户输入
  ├─ 客户端自管历史
  │    └─ 本地 history + 新输入 ──→ Provider
  │
  └─ 上一轮响应 ID
       └─ 新输入 + last_response_id ──→ Provider
                                      │
                       ID 失效时 ────┘
                       本地 history ──→ Provider（建立新链）
~~~

这里的 Provider 是 MockStatefulProvider：它只在内存中保存数据，用来让我们看清请求形状。它不是实际供应商 SDK，也不代表某一家服务的精确字段或保留策略。

## 三、关键数据结构

### ConversationItem：一条带角色的对话项目

~~~python
@dataclass(frozen=True)
class ConversationItem:
    role: Role
    content: str
~~~

它表示一条用户或助手消息。真实接口可能还有工具调用、工具结果、图片等 typed items；Demo 先只保留最小的 user 和 assistant 两种角色，避免被细节淹没。

### ClientManagedConversation：完整历史在应用手里

~~~python
@dataclass
class ClientManagedConversation:
    history: list[ConversationItem]
~~~

每一轮调用前，新的用户消息先加入 history；调用时把整个 history 传给 Provider。好处是应用不依赖服务端引用，代价是应用要自行裁剪、删除和控制上下文预算。

### PreviousResponseConversation：上一轮响应 ID 加本地恢复记录

~~~python
@dataclass
class PreviousResponseConversation:
    task_id: str
    history: list[ConversationItem]
    last_response_id: str | None
    recovery_count: int
~~~

last_response_id 表示上一轮由供应商返回的响应 ID。它只能原样保存和回传，不能被当作用户 ID、订单 ID 或业务主键。

history 仍然存在，不是为了正常每轮重传，而是为了供应商状态到期、删除或迁移时重建最小上下文。

## 四、客户端自管历史如何发送

核心函数是 send_with_client_history：

~~~python
conversation.history.append(user_message(text))
response = provider.create(conversation.history)
conversation.history.extend(response.output_items)
~~~

第二轮执行时，conversation.history 已包含：

~~~text
第 1 轮用户消息
第 1 轮助手输出
第 2 轮用户消息
~~~

所以终端会显示第二轮“应用发送项目数”为 3。这正是客户端自管历史的特点。

## 五、上一轮响应 ID 如何发送

核心函数是 send_with_previous_response_id：

~~~python
response = provider.create(
    (new_item,),
    previous_response_id=conversation.last_response_id,
)
~~~

第二轮只有 new_item 出现在请求体里；MockStatefulProvider 根据 last_response_id 在自己的内存中补回第一轮的上下文。终端会显示：

~~~text
应用发送项目数：1
服务端最终可见上下文项目数：3
~~~

这说明“应用发送得少”不等于“模型看得少”；只是历史从请求体移到了供应商的服务端状态。

## 六、旧响应 ID 为什么会失效

Demo 会调用 provider.forget(last_response_id)，模拟：

- 供应商保留期到期；
- 用户删除了相关会话；
- 跨供应商迁移；
- 应用引用了错误、过期或无权限访问的 ID。

下一轮使用旧 ID 会抛出 ProviderStateNotFoundError。函数不会再次使用相同 ID 反复重试，而是用 conversation.history 发起一个新的无状态请求：

~~~python
response = provider.create(conversation.history)
conversation.recovery_count += 1
conversation.last_response_id = response.response_id
~~~

恢复后会得到新的响应 ID，应用继续保存它，以便后续轮次再次走正常的轻量续接。

> [!warning] 恢复前先查副作用
> 这个 Demo 没有工具和写操作。真实系统若上一轮可能创建退款、发送邮件或更新数据库，恢复前必须按幂等键查询实际结果，不能因为模型引用失效就重复执行。

## 七、怎样读终端输出

每一轮会打印三项：

- 应用发送项目数：实际放进这次 API 请求的项目数；
- 上一轮响应 ID：应用是否尝试让供应商续接；
- 服务端最终可见上下文项目数：MockProvider 找回历史后用于生成回复的总项目数。

对比两种模式最重要的两行：

~~~text
客户端自管历史，第 2 轮：应用发送项目数：3
响应 ID 续接，第 2 轮：应用发送项目数：1
~~~

但它们在模型可见上下文上都可以是 3 项。差别在于：谁负责保存和恢复前面的项目。

## 八、测试覆盖什么

test_stateful_api_demo.py 覆盖四件事：

1. 客户端自管历史会在第二轮重传之前的项目。
2. 响应 ID 模式会在第二轮只发送新项目，并回传上一轮 ID。
3. 旧 ID 失效后会使用本地历史恢复，而不是重复调用旧 ID。
4. CLI 输出会明确展示恢复次数和发送项目数。

## 九、动手练习

- 给 ConversationItem 增加 type 字段，再加入一个 tool_call 和 tool_result，观察恢复时为什么不能只保存最终文本。
- 给 PreviousResponseConversation 增加 user_id 和 tenant_id；在发送前做确定性权限校验。
- 给每条用户消息增加 idempotency_key，思考网络超时时如何避免同一条消息或同一个写操作重复执行。

## 参考资料

- [[01-06-现代状态 API|01-06 · 现代状态 API]] —— 解释状态 API、业务事实、保留和恢复边界。
- [[01-04-流式输出|01-04 · 流式输出]] —— 说明要等一轮完成后，才能安全地把完整 typed items 用作后续上下文。
- [[01-12-上下文预算|01-12 · 上下文预算]] —— 解释为什么保存历史后仍需要裁剪和预算。
