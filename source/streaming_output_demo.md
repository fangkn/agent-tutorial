---
title: "streaming_output_demo.py 说明"
tags:
  - python
  - demo
  - streaming
  - agent
aliases:
  - "流式输出 Demo 说明"
status: pending
updated: 2026-08-20
---

# streaming_output_demo.py 说明

> [!note] 摘要
> 这个 Demo 把模型返回的流式数据拆成一件件有顺序的事件，再用一个累加器拼回文本、工具调用参数和最终状态。它重点演示“如何观察和管理流式响应”，当前不会真正执行天气工具。

对应小节：[[01-04-流式输出|第 1 章 · 01-04 流式输出]]

## 一、先看整体流程

可以先把脚本看成一条流水线：

~~~text
mock_events() 或 openai_compatible_events()
        │
        ▼
    StreamEvent
        │
        ▼
      run_stream()
       ├─ StreamAccumulator：保存已经收到的内容
       └─ render_event：把当前事件打印出来
        │
        ▼
      输出最终摘要
~~~

这里有三个关键问题：

- 数据从哪里来？默认来自 mock_events()，真实模式来自 openai_compatible_events()。
- 每次收到什么？统一转换成 StreamEvent，不让后面的代码直接依赖某一家供应商的原始格式。
- 收到以后怎么处理？run_stream() 把事件交给 StreamAccumulator，累积文本、工具参数和状态。

## 二、两种运行模式

### 1. mock 模式：不需要 API Key

mock 是“模拟数据”。脚本自己生成一组固定事件，因此没有网络请求，也不需要供应商账号：

~~~bash
python source/streaming_output_demo.py
~~~

它适合第一次学习时观察事件顺序，也适合自动化测试。即使没有网络，读者仍然可以重复看到文本分片、工具参数分片、结束事件和取消事件。

### 2. live 模式：连接 OpenAI 兼容接口

live 模式通过 HTTP 请求连接 Chat Completions 的流式接口。示例使用 DeepSeek：

~~~bash
export DEEPSEEK_API_KEY="sk-xxxx"
python source/streaming_output_demo.py --mode live
~~~

API Key 只从环境变量读取。脚本默认会请求：

~~~text
<base-url>/chat/completions
~~~

供应商返回的原始数据可能是 SSE（Server-Sent Events，服务器发送事件）格式。脚本会先解析 SSE，再转换成内部的 StreamEvent。

## 运行指南：从零把脚本跑起来

### 第 1 步：确认 Python 环境

这个 Demo 只使用 Python 标准库，不需要先安装第三方依赖。建议使用 Python 3.11 或更高版本：

~~~bash
python3 --version
~~~

如果终端显示 Python 3.11 或更高版本，就可以继续。Windows 用户如果没有 python3 命令，可以把下面命令中的 python3 换成 python。

### 第 2 步：进入仓库目录

如果你当前还不在项目目录，先执行：

~~~bash
cd /Users/renzhiqiang/github/agent-tutorial
~~~

也可以在文件管理器或 IDE 中打开这个仓库，然后在它的终端里执行后续命令。判断当前目录是否正确，可以检查脚本文件：

~~~bash
ls source/streaming_output_demo.py
~~~

Windows PowerShell 可以使用：

~~~powershell
Get-ChildItem source/streaming_output_demo.py
~~~

### 第 3 步：先查看帮助

先运行帮助命令，确认脚本可以启动，并查看所有选项：

~~~bash
python3 source/streaming_output_demo.py --help
~~~

如果能看到 mock、live、cancel-after、delay、base-url 和 model 等参数，说明脚本入口正常。

### 第 4 步：运行默认 mock Demo

第一次运行建议使用 mock 模式。它不访问网络、不需要 API Key，直接使用脚本内置的模拟事件：

~~~bash
python3 source/streaming_output_demo.py
~~~

你会看到事件逐步打印出来，最后看到类似以下几类信息：

- 响应开始；
- 文本片段陆续到达；
- 工具名称和参数片段陆续到达；
- token 用量和结束原因；
- 最终状态、拼接后的文本和工具参数。

这个命令运行成功，就说明本地 Python 环境和 Demo 的默认路径都正常。

### 第 5 步：观察取消流程

下面的命令会在第 5 个事件前模拟取消：

~~~bash
python3 source/streaming_output_demo.py --cancel-after 5
~~~

预期结果是最终状态显示 CANCELLED。这个场景用来确认：取消后不再继续消费事件，并且真实网络模式需要关闭上游连接。

### 第 6 步：调整 mock 输出速度

默认每个事件间隔约 0.08 秒。如果想让事件更快出现，可以设置为 0：

~~~bash
python3 source/streaming_output_demo.py --delay 0
~~~

如果想慢一点观察每个事件，可以设置更大的秒数，例如：

~~~bash
python3 source/streaming_output_demo.py --delay 0.5
~~~

### 第 7 步：运行单元测试

在仓库根目录执行：

~~~bash
python3 -m unittest source.test_streaming_output_demo -v
~~~

看到 OK，表示测试通过。测试覆盖文本拼接、工具参数拼接、重复完成事件和取消路径。

还可以先检查 Python 语法：

~~~bash
python3 -m py_compile source/streaming_output_demo.py source/test_streaming_output_demo.py
~~~

### 第 8 步：需要真实接口时再运行 live 模式

live 模式会访问真实的 OpenAI 兼容 Chat Completions 接口。先在当前终端设置 API Key：

~~~bash
export DEEPSEEK_API_KEY="sk-xxxx"
python3 source/streaming_output_demo.py --mode live
~~~

Windows PowerShell 写法：

~~~powershell
$env:DEEPSEEK_API_KEY = "sk-xxxx"
python source/streaming_output_demo.py --mode live
~~~

默认连接 DeepSeek。如果要使用其他 OpenAI 兼容服务，需要同时调整 API 根地址和模型：

~~~bash
python3 source/streaming_output_demo.py \
  --mode live \
  --base-url "https://example.com/v1" \
  --model "your-model"
~~~

live 模式缺少 API Key 时，脚本会明确提示并退出，不会偷偷切回 mock 模式。API Key 不要写入源码、README、命令截图或提交到 Git。

### 如果你已经进入 source 目录

上面的命令假设当前目录是仓库根目录。若你已经执行了：

~~~bash
cd /Users/renzhiqiang/github/agent-tutorial/source
~~~

则脚本命令要去掉前面的 source/：

~~~bash
python3 streaming_output_demo.py
python3 streaming_output_demo.py --cancel-after 5
python3 -m unittest test_streaming_output_demo -v
~~~

### DeepSeek live 示例

如果你当前已经在 source 目录，并且已经通过环境变量设置了新的 API Key，可以这样运行指定模型和问题：

~~~bash
export DEEPSEEK_API_KEY="请替换成你自己的新 Key"
python3 streaming_output_demo.py \
  --mode live \
  --base-url "https://api.deepseek.com" \
  --model "deepseek-v4-pro" \
  --prompt "请查询北京现在的天气，单位用摄氏度"
~~~

这个示例没有使用 --api-key 参数，脚本会自动读取 DEEPSEEK_API_KEY。模型提出天气工具调用后，Demo 只收集并展示调用参数，不会真正执行天气查询。

## 三、主要对象和函数

### StreamStatus：记录响应走到哪一步

它是一个枚举，表示流式响应的生命周期：

- STARTED：已经开始，但还没有收到正文。
- STREAMING：正在接收文本或工具参数。
- COMPLETED：正常完成。
- FAILED：发生错误。
- CANCELLED：被用户或程序取消。

用枚举而不是到处写字符串，可以减少拼写错误，也让状态判断更清楚。

### StreamEvent：统一的内部事件

StreamEvent 是一个不可修改的数据对象。它把不同供应商的原始返回统一成 Demo 自己能理解的格式：

| 字段 | 通俗解释 |
| --- | --- |
| type | 这件事是什么，例如 text.delta、tool_args.delta、response.completed。 |
| delta | 本次新收到的一小段文本，不是完整答案。 |
| call_id | 本次工具调用的编号，用来区分多个工具调用。 |
| tool_name | 工具名称，例如 get_weather。 |
| arguments_delta | 工具参数的一小段 JSON 字符串。 |
| finish_reason | 供应商说明为什么结束，例如因为产生了工具调用。 |
| usage | token 用量等统计信息。 |
| error | 错误说明。 |

例如：

~~~python
StreamEvent("text.delta", delta="你好")
~~~

表示“这次收到的事件是文本增量，新增文本为‘你好’”。

### StreamAccumulator：保存已经收到的内容

模型的流式响应不是一次性给出完整答案，所以脚本需要一个地方保存中间结果。StreamAccumulator 负责：

- 把多个 text.delta 片段放进 text_parts，最后拼成完整文本。
- 把同一个工具调用的多个 arguments_delta 片段放进列表，最后拼成完整 JSON。
- 记录开始、进行中、完成、失败和取消等状态。
- 保存 usage、finish_reason 和错误信息。
- 发现重复的 response.completed 时不重复完成，而是增加 duplicate_completions 计数。

### mock_events()：生成教学用事件

这是一个生成器。它通过 yield 一次返回一个事件，模拟真实接口逐步返回数据的过程。它故意把天气工具的参数拆成多段，例如：

~~~text
'{"city"'
':"北京",'
'"unit"'
':"celsius"}'
~~~

这些片段单独看都不一定是完整 JSON，必须按照原顺序拼接后才能解析。

### openai_compatible_events()：读取真实 SSE 响应

这个函数负责连接真实接口，主要工作如下：

1. 组装请求地址、请求头和请求体。
2. 设置 stream=True，要求供应商持续返回数据。
3. 逐行读取 SSE 数据。
4. 解析每行 data: 后面的 JSON。
5. 把供应商字段转换成 StreamEvent。
6. 看到 [DONE] 或结束信息时，产生完成事件。
7. 在 finally 中关闭上游响应，避免连接泄漏。

它还会用 pending_tool_ids 记住“工具在流中的位置”和“工具调用 ID”的对应关系。因为工具名称、调用 ID、参数可能不会在同一个数据片段中同时到达。

### render_event()：只负责观察

render_event() 把事件打印到终端，例如打印新增文本、工具名称或工具参数片段。它不负责改变状态，也不执行工具。

这是一个重要的职责划分：

- StreamAccumulator 负责理解和保存数据。
- render_event 负责把数据展示给人看。

### run_stream()：把所有部分串起来

这是脚本的主循环。它会：

1. 使用 enumerate(events, start=1) 给每个事件编号。
2. 在取消条件满足时停止读取后续事件。
3. 把当前事件交给 accumulator.consume(event)。
4. 调用 render_event(event) 打印观察结果。
5. 遇到失败或取消状态时停止。
6. 最后打印完整文本、工具参数、用量和最终状态。

events 可以是 mock 生成器，也可以是真实接口生成器，所以 run_stream() 不需要知道数据究竟来自哪里。

## 补充：初学者需要知道的 Python 写法

这个 Demo 同时用到了几种常见的 Python 语法。先把它们看懂，再回头看主循环会更容易。

### from __future__ import annotations

这一行让类型注解延迟处理。简单说，Python 不会在定义函数或类的当下立刻计算注解，而是先把它当作注解信息保存下来。

它的好处是：

- 类型注解可以引用稍后才定义的类型。
- 减少部分循环引用和导入顺序问题。
- 让类型注解更像给开发者和类型检查器看的说明。

它不会改变函数真正的运行逻辑，也不会自动做运行时类型检查。

### @dataclass 和 @dataclass(frozen=True)

dataclass 是一个类装饰器。它会根据类中声明的字段，自动生成初始化方法等常用代码，因此适合表示“只装数据的对象”。

例如 StreamEvent 可以直接这样创建：

~~~python
event = StreamEvent("text.delta", delta="你好")
~~~

frozen=True 表示创建后不能重新给字段赋值：

~~~python
event.type = "error"  # 会报错
~~~

这样可以避免事件被后续代码意外修改。要注意，它主要限制对象字段重新绑定；如果字段内部本身是可变字典或列表，仍要谨慎处理。

### yield

yield 用来编写生成器。它和 return 一样可以把一个值交给调用方，但 return 会结束函数，yield 只会暂停函数：

~~~python
def numbers():
    yield 1
    yield 2
~~~

for 循环第一次取到 1 时，函数暂停在第一个 yield；下一次继续取值时，函数从那里往下执行，再取到 2。mock_events() 正是用这个机制模拟“事件陆续到达”。

### enumerate(events, start=1)

enumerate 会同时提供序号和元素：

~~~python
for event_number, event in enumerate(events, start=1):
    print(event_number, event)
~~~

这里 event_number 是从 1 开始的事件编号，event 是当前事件。start=1 只是为了让终端显示更符合人的阅读习惯；默认序号其实从 0 开始。

### print(..., file=output)

print 默认把文字输出到终端，也就是 sys.stdout。file=output 表示把文字写到指定的输出对象。

在这个 Demo 里，output 默认是 sys.stdout；单元测试可以传入一个内存中的 StringIO，于是测试能够读取打印结果，而不必真的操作终端。这是一种让代码更容易测试的写法。

## 四、mock 模式按什么顺序执行

默认运行时，事件大致按下面顺序产生：

1. response.started：响应开始。
2. 三个 text.delta：文本被拆成三段返回。
3. tool_call.started：模型提出调用 get_weather。
4. 四个 tool_args.delta：工具参数 JSON 被拆成四段返回。
5. tool_args.done：参数片段发送完毕。
6. usage：发送 token 使用量。
7. response.finish：供应商说明本轮因为工具调用而结束。
8. 第一个 response.completed：正常完成。
9. 第二个 response.completed：故意模拟重复完成事件。

最后一个事件的作用是提醒读者：网络重试、供应商实现或上游适配层可能出现重复结束信号，业务代码应当幂等处理，不能因为第二次结束就重复结算、重复发消息或重复执行工具。

## 五、live 模式如何把 SSE 变成事件

一次真实的流式请求可以简化理解为：

~~~text
HTTP 请求
  ↓
data: {"choices":[{"delta":{"content":"你"}}]}
  ↓
data: {"choices":[{"delta":{"content":"好"}}]}
  ↓
data: {"choices":[{"delta":{"tool_calls":[...]}}]}
  ↓
data: [DONE]
~~~

脚本不会把每个 data: 行直接交给业务层，而是进行一次归一化：

- delta.content 转成 StreamEvent("text.delta", ...)。
- delta.tool_calls 转成 tool_call.started 和 tool_args.delta。
- finish_reason 转成 response.finish。
- usage 信息转成 usage。
- [DONE] 转成 response.completed。

这样做的好处是，后面的状态机只需要认识内部事件，不需要在各处重复判断 OpenAI 兼容接口的字段结构。

## 六、工具调用到底在哪里执行

### 当前 Demo 不执行工具

当前代码中，天气工具只出现在请求里的工具描述中。模型返回工具名称和参数后，脚本会：

- 收集工具名称；
- 拼接并解析参数；
- 把结果打印出来。

脚本中没有真正的 get_weather() 函数调用，也没有访问天气服务。因此看到 tool_call.started 和 tool_args.delta，只表示“模型提出了一个工具调用”，不表示天气已经查到了。

### 真实应用通常在哪里执行

真实应用一般在“工具参数已经收集完成，并通过安全检查”之后执行。简化流程如下：

~~~text
收到工具参数
    ↓
拼接完整 JSON
    ↓
校验工具名称和参数 Schema
    ↓
检查权限、风险和超时
    ↓
从允许的工具注册表中找到函数
    ↓
执行工具
    ↓
把工具结果作为下一轮输入交回模型
~~~

示意代码：

~~~python
TOOLS = {"get_weather": get_weather}

tool_name = accumulator.tool_names[call_id]
arguments = accumulator.parsed_tool_arguments()[call_id]

if tool_name not in TOOLS:
    raise ValueError("工具不在允许列表中")

result = TOOLS[tool_name](**arguments)
~~~

这段代码只是说明执行位置，不应直接当成生产实现。生产环境还需要参数 Schema 校验、权限控制、超时、取消、审计、幂等和错误回传。尤其不能把模型输出的工具名称直接当成 Python 函数名执行。

## 七、脚本中的状态机

可以把状态变化理解成：

~~~text
STARTED
   └─ 收到文本或工具参数 ──> STREAMING
                                  ├─ 正常结束 ──> COMPLETED
                                  ├─ 出错 ──────> FAILED
                                  └─ 取消 ──────> CANCELLED
~~~

这里要区分两个结束概念：

- response.finish：供应商说明“为什么结束这轮输出”，例如要调用工具。
- response.completed：整个响应生命周期已经完成。

因此，看到 response.finish 并不一定意味着所有清理工作已经完成；通常还要等待最终完成事件，或由上层明确结束连接。

## 八、取消和错误是怎么处理的

### 模拟取消

使用 --cancel-after 可以在第 N 个事件前取消：

~~~bash
python source/streaming_output_demo.py --cancel-after 5
~~~

取消时，run_stream() 会调用 accumulator.cancel(...)，并停止继续消费事件。

### 用户按下 Ctrl-C

主循环捕获 KeyboardInterrupt，将状态标记为 CANCELLED。真实网络模式还需要关闭上游 HTTP 响应；当前 live 生成器通过 finally 关闭响应，避免连接继续占用。

### 接口返回错误

如果上游返回错误事件，脚本会生成 error 事件，累加器把状态改为 FAILED，主循环停止并打印错误原因。错误不应该被当成普通文本拼接。

## 九、如何运行和测试

查看命令帮助：

~~~bash
python source/streaming_output_demo.py --help
~~~

运行 mock Demo：

~~~bash
python source/streaming_output_demo.py
~~~

运行取消场景：

~~~bash
python source/streaming_output_demo.py --cancel-after 5
~~~

运行单元测试：

~~~bash
python -m unittest source.test_streaming_output_demo -v
~~~

测试重点不是“输出长得像不像”，而是验证：

- 文本片段可以按顺序拼接。
- 工具参数片段可以拼成合法 JSON。
- 重复完成事件不会重复完成。
- 取消后状态为 CANCELLED。
- live 模式缺少 API Key 时会明确报错，而不是悄悄改用其他模式。

## 十、当前 Demo 的边界

这个脚本是教学 Demo，不是完整的生产级流式网关。阅读时需要知道以下边界：

- 当前不会执行工具，只演示工具调用事件和参数收集。
- SSE 解析覆盖常见的单行 data: 事件，不是完整 SSE 协议实现。
- 多个 choice 和更复杂的并行工具调用只做了基础处理。
- 工具参数是分片到达的，不能把每个片段直接当成完整 JSON。
- 生产环境应优先通过环境变量或密钥管理系统提供 API Key，不要把密钥放进命令历史、源码或日志。
- 网络突然断开时，生产代码还应明确记录失败原因、释放资源并决定是否重试。
- finish_reason、完成事件、usage 和工具结果属于不同层次，不能混成一个“字符串结束标记”。

## 验收标准

读完并运行这个 Demo 后，至少应该能够回答：

- 为什么流式输出需要把内容拆成事件？
- StreamEvent 为什么要做一层统一格式？
- 为什么 text.delta 和 tool_args.delta 不能直接当作最终结果？
- 工具调用参数在哪里拼接，真正的工具执行应该放在哪里？
- response.finish 和 response.completed 有什么区别？
- 取消请求时为什么要同时关闭上游连接？
- mock 模式为什么对学习和测试有价值？

## 参考资料

- [[01-04-流式输出|第 1 章 · 01-04 流式输出]]
- [streaming_output_demo.py](streaming_output_demo.py)
- [Python json 文档](https://docs.python.org/3/library/json.html)
- [Python urllib.request 文档](https://docs.python.org/3/library/urllib.request.html)
