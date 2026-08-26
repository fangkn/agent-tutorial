# agent-tutorial

面向初学者的 **Agent 开发学习教程** 配套仓库。教程从 LLM API 基础讲起，逐步覆盖工具调用、MCP、RAG、记忆、编排与生产化上线。

本仓库包含：

- `agent-learning-plan.md`（含第 0 阶段汇总）、`01-标题.md` 至 `06-标题.md`、`00-01-标题.md` 至 `00-17-标题.md`、`01-01-标题.md` 至 `01-15-标题.md`、`02-01-标题.md` 至 `02-12-标题.md`、`03-01-标题.md` 至 `03-14-标题.md` 以及 Python 专题笔记 —— 适合 Obsidian/普通笔记阅读的学习计划、章节总览、小节笔记和基础语法笔记。
- `agent-learning-resources.md` —— 统一记录文章、官方文档、课程、视频、论文和开源项目的学习状态、结论与下一步。
- `source/` —— 可运行的源码示例，配合教程动手实践。
- `AGENTS.md` —— 笔记维护规则。

---

## 目录结构

```
agent-tutorial/
├── agent-learning-plan.md           # 学习路线笔记
├── agent-learning-resources.md      # 学习资料台账
├── 01-标题.md … 06-标题.md           # 章节 Markdown 笔记
├── 00-01-标题.md … 00-17-标题.md     # 第 0 章独立小节笔记
├── 01-01-标题.md … 01-15-标题.md     # 第 1 章独立小节笔记
├── 02-01-标题.md … 02-12-标题.md     # 第 2 章独立小节笔记
├── 03-01-标题.md … 03-14-标题.md     # 第 3 章独立小节笔记
├── Python-装饰器语法.md              # Python 初学者专题笔记
├── README.md                       # 本文件
├── requirements.txt                # DeepSeek Demo 依赖清单（openai + requests）
├── source/                         # 源码示例
│   ├── deepseek_auth_demo.py       # DeepSeek 鉴权与调用 Demo（openai SDK + 裸 requests）
│   ├── streaming_output_demo.py    # 流式事件、增量拼接、工具参数分片与取消 Demo（零依赖）
│   ├── streaming_output_demo.md    # 流式 Demo 的执行逻辑说明
│   ├── test_streaming_output_demo.py # 流式 Demo 单元测试
│   ├── structured_output_demo.py   # JSON、Schema、业务规则与权限四层校验 Demo（零依赖）
│   ├── test_structured_output_demo.py # 结构化输出 Demo 单元测试
│   ├── stateful_api_demo.py        # 客户端历史与上一轮响应 ID 续接 Demo（零依赖）
│   ├── stateful_api_demo.md        # 现代状态 API Demo 的代码解读
│   ├── test_stateful_api_demo.py   # 现代状态 API Demo 单元测试
│   ├── prompts/ticket_classifier/  # 可直接使用的 zero-shot / few-shot 工单分类 Prompt
│   ├── evals/ticket_classifier_holdout.jsonl # 与示例隔离的工单分类评测集
│   └── llm-api-playground/         # LLM API 协议切换 Playground（零依赖 Python 服务端）
│       └── server.py
└── AGENTS.md                       # 教程与笔记维护规则
```

---

## 如何使用 source 源码

`source/` 中的部分示例会调用真实 LLM API，需要 API Key；流式与结构化输出 Demo 默认使用零依赖 mock 数据。任何真实 Key 都必须通过环境变量 / `.env` 注入，**不要硬编码进代码或提交到 git**。

建议先把依赖装进独立的 Python 虚拟环境，避免污染系统 Python。

### Python 虚拟环境（推荐，Windows CMD）

```bat
:: 进入仓库根目录
cd /d d:\github\agent-tutorial

:: 1. 创建虚拟环境（生成 .venv 目录）
python -m venv .venv

:: 2. 激活虚拟环境（Windows CMD）
.venv\Scripts\activate.bat

:: 3. 激活后命令行前会出现 (.venv) 提示符，
::    之后所有 pip install / python 都只作用于这个环境
```

退出虚拟环境：`deactivate`

> 注意：`.venv/` 含本机路径与依赖，应加入 `.gitignore` 不要提交。

### 环境准备

- 安装 **Python 3.8+**（用上面的 venv 隔离依赖）。
- 准备至少一个 LLM 服务商的 API Key（OpenAI / Anthropic / DeepSeek 任选）。

---

### 1. DeepSeek 鉴权与调用 Demo

文件：`source/deepseek_auth_demo.py`

**作用**：演示两类调用方式，重点讲清「鉴权到底长什么样」：

- 方式一（推荐）：用官方 `openai` SDK，只把 `base_url` 改成 DeepSeek，其余与调用 OpenAI 完全一致（含流式）。
- 方式二（看本质）：用裸 `requests` 手写 HTTP，看清 `Authorization: Bearer <sk-xxxx>` 鉴权头。

**安装依赖（在已激活的虚拟环境中）**：

```bash
# requirements.txt 位于仓库根目录，一次性安装全部所需依赖
pip install -r requirements.txt
```

> `requirements.txt` 仅包含 `openai` 与 `requests`；`llm-api-playground` 服务端零依赖，无需安装任何包。

**设置 API Key（环境变量）**：

```bash
# Linux / macOS
export DEEPSEEK_API_KEY="sk-xxxx"

# Windows PowerShell
$env:DEEPSEEK_API_KEY="sk-xxxx"
```

> 脚本启动时会读取 `DEEPSEEK_API_KEY`，未设置会直接报错并提示你如何配置。

**运行**：

```bash
cd source
python deepseek_auth_demo.py
```

输出会依次打印三种调用方式的回复与 token 用量。想换模型，改脚本顶部的 `MODEL`（推理模型用 `"deepseek-reasoner"`）。

---

### 2. 流式输出事件 Demo

文件：`source/streaming_output_demo.py`

**作用**：用零依赖的 mock 事件演示流式状态机、文本增量、工具参数分片、usage、重复结束事件和取消。默认模式不需要 API Key；`--mode live` 可以连接 DeepSeek 或其他 OpenAI 兼容的 Chat Completions 流式接口。

说明文档：`source/streaming_output_demo.md`，按执行顺序解释事件归一化、状态累加、SSE 解析、取消处理，以及当前 Demo 为什么不会真正执行工具。

```bash
cd source

# 零依赖演示：观察文本片段、工具参数片段和最终状态
python streaming_output_demo.py

# 在第 5 个事件前模拟取消，验证取消路径
python streaming_output_demo.py --cancel-after 5

# 运行单元测试
python -m unittest test_streaming_output_demo.py
```

连接真实接口（Key 只从环境变量读取）：

```bash
export DEEPSEEK_API_KEY="sk-xxxx"
python streaming_output_demo.py --mode live
```

Demo 只负责收集模型提出的工具调用参数，不会执行天气工具；真实应用仍需自行完成权限校验、工具执行、超时、审计和取消时关闭上游连接。

---

### 3. 重试与容错 Demo

文件：`source/retry_tolerance_demo.py`

**作用**：用最多三次的模型调用包装器演示四条路径：429 遵守 `Retry-After` 后成功、400 参数错误立即失败、持续超时达到三次上限，以及退避等待期间的用户取消。默认完全使用 mock，不访问网络，也不需要 API Key。

说明文档：`source/retry_tolerance_demo.md`。

```bash
# 依次运行四条路径
python source/retry_tolerance_demo.py

# 只运行一条路径
python source/retry_tolerance_demo.py --scenario timeout

# 运行单元测试
python -m unittest source/test_retry_tolerance_demo.py
```

---

### 4. LLM API 协议切换 Playground
### 3. 结构化输出校验 Demo

文件：`source/structured_output_demo.py`

**作用**：演示模型输出从“可解析 JSON”到“可以安全进入业务流程”之间必须经过的四层校验：JSON 解析、Schema（字段/类型/枚举/未知字段）、业务规则、权限。默认 mock 数据覆盖合法结果、半截 JSON、非法枚举、额外字段、业务规则冲突和无权限用户。

```bash
cd source

# 零依赖运行所有场景；“拒绝”是预期的安全结果
python3 structured_output_demo.py

# 单独观察 Schema 如何拒绝未知字段 is_admin
python3 structured_output_demo.py --case schema-extra-field

# 运行单元测试
python3 -m unittest test_structured_output_demo.py -v
```

这个 Demo 不调用模型、网络、工具或数据库。它的目的是建立一个明确边界：JSON 合法或 strict 输出都不能替代业务与权限校验。

---

### 4. 现代状态 API Demo

文件：source/stateful_api_demo.py

**作用**：用内存 mock 对比两种多轮交互方式：客户端自管完整历史，或应用保存上一轮响应 ID、默认只发送新输入。Demo 还会模拟旧 ID 被删除，展示为什么应用仍要保存本地恢复记录。

~~~bash
cd source

# 同时运行两种模式，并观察旧响应 ID 失效后的恢复
python3 stateful_api_demo.py

# 只观察正常的响应 ID 续接
python3 stateful_api_demo.py --mode previous-response-id --no-simulate-loss

# 运行单元测试
python3 -m unittest test_stateful_api_demo.py -v
~~~

逐步解读：[source/stateful_api_demo.md](source/stateful_api_demo.md)。这个 Demo 不调用模型、网络、工具或数据库。

---

### 5. LLM API 协议切换 Playground

文件：`source/llm-api-playground/server.py`

**作用**：一个**零依赖**（仅 Python 标准库）的本地服务端，可在 OpenAI / Anthropic / DeepSeek 三种协议之间切换，把「各家请求怎么拼、鉴权头长什么样」直观地展示出来。支持非流式（`/api/call`）和流式 SSE（`/api/stream`）。未配置 Key 时自动进入**演示模式**（返回模拟响应，便于先看结构）。

**运行（最简，演示模式）**：

```bash
cd source/llm-api-playground
python server.py            # 默认 http://localhost:3000
# 自定义端口：
PORT=8080 python server.py
```

> 该服务端**零依赖**（仅标准库），无需 `pip install`；在已激活的 `.venv` 里或系统 Python 下直接运行都行。

**配置真实调用（可选）**：

新建 `source/llm-api-playground/.env`，填入对应 Key（服务端启动时会自动加载）：

```ini
OPENAI_API_KEY=sk-xxxx
ANTHROPIC_API_KEY=sk-xxxx
DEEPSEEK_API_KEY=sk-xxxx
# 可选：自定义代理 / 兼容端点
# OPENAI_BASE_URL=https://api.openai.com/v1
# ANTHROPIC_BASE_URL=https://api.anthropic.com
# DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
```

配置后重启 `server.py` 即可发起真实请求（终端日志会显示 `已配置(真实调用)`）。

**接口说明**：

| 方法 + 路径        | 说明                                                          |
| ------------------ | ------------------------------------------------------------- |
| `GET  /`           | 返回前端页面 `public/index.html`（见下方「已知问题」）。        |
| `POST /api/call`   | 非流式调用，请求体含 `provider / model / system / user / messages / temperature / max_tokens`，返回请求（Key 已掩码）与响应。 |
| `POST /api/stream` | 流式（SSE）调用，逐 token 推送，浏览器中断时自动关闭上游。     |

**已知问题（需注意）**：

- 服务端默认会读取 `source/llm-api-playground/public/index.html` 作为前端页面，但本仓库**尚未包含该前端文件**，`GET /` 当前会返回 404。接口（`/api/call`、`/api/stream`）本身可正常工作，可用 `curl` / Postman 或自行补一个前端页面来验证。
- docstring 里提到的 `.env.example` 模板在本仓库中也未提供，请直接按上面的示例新建 `.env`。

**用 curl 快速验证（演示模式即可）**：

```bash
curl -X POST http://localhost:3000/api/call \
  -H "Content-Type: application/json" \
  -d '{"provider":"deepseek","user":"用一句话解释什么是上下文工程。"}'
```

---

## 运行小提示

- 所有 Key 都通过环境变量或 `.env` 读取，提交代码前请确认 `.env` 与 `.venv/` 已被忽略（建议加入 `.gitignore`），避免泄露密钥与本机依赖。
- 笔记以 Markdown 为内容源，使用 Obsidian 或任意 Markdown 阅读器打开即可。
