"""
DeepSeek API 调用 Demo —— 鉴权与 SDK 调用
============================================

目标：演示两类调用方式
  1) 推荐：使用 openai SDK（DeepSeek 接口与 OpenAI 完全兼容，只换 base_url）
  2) 原理：使用 requests 裸写 HTTP，看清鉴权头到底长什么样

鉴权核心：
  DeepSeek 使用 Bearer Token。把 API Key 放进请求头
      Authorization: Bearer <你的 sk-xxxx>
  服务端据此确认你是谁、有没有额度。

密钥管理（重要）：
  API Key 千万不要硬编码进代码或提交到 git。
  用环境变量读取：export DEEPSEEK_API_KEY="sk-xxxx"
  Windows PowerShell:  $env:DEEPSEEK_API_KEY="sk-xxxx"
"""

import os

# ---- 0. 读取密钥（优先走环境变量，避免泄露）-------------------------------
API_KEY = os.getenv("DEEPSEEK_API_KEY")
if not API_KEY:
    raise RuntimeError(
        "未找到环境变量 DEEPSEEK_API_KEY。\n"
        "请先设置：export DEEPSEEK_API_KEY='sk-xxxx'（Linux/Mac）\n"
        "或：$env:DEEPSEEK_API_KEY='sk-xxxx'（Windows PowerShell）"
    )

# DeepSeek 官方兼容端点
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"  # 通用对话模型；推理模型用 "deepseek-reasoner"


# ======================================================================
# 方式一：openai SDK（推荐，最省心）
# ======================================================================
def call_with_openai_sdk():
    """用官方 openai 包，仅改 base_url 即可调用 DeepSeek。"""
    from openai import OpenAI

    # 关键就这一行：base_url 指向 DeepSeek，api_key 即鉴权凭证
    client = OpenAI(api_key=API_KEY, base_url=DEEPSEEK_BASE_URL)

    messages = [
        {"role": "system", "content": "你是一个简洁友好的助手。"},
        {"role": "user", "content": "用一句话解释什么是上下文工程（context engineering）。"},
    ]
    print("[SDK] messages：", messages)

    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.7,
        max_tokens=200,
    )

    # 回复在 choices[0].message.content
    print("[SDK] 回复：", resp.choices[0].message.content)
    # 查看本次消耗的 token（鉴权通过后，服务端会返回用量）
    print("[SDK] 用量：", resp.usage)


def call_with_openai_stream():
    """同样的 SDK，开启流式（stream=True）逐字输出。"""
    from openai import OpenAI

    client = OpenAI(api_key=API_KEY, base_url=DEEPSEEK_BASE_URL)

    stream = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": "用三句话介绍 DeepSeek。"}],
        stream=True,
    )
    print("[SDK 流式] ", end="", flush=True)
    for chunk in stream:
        delta = chunk.choices[0].delta.content or ""
        print(delta, end="", flush=True)
    print()  # 换行


# ======================================================================
# 方式二：requests 裸写 HTTP（看清鉴权本质）
# ======================================================================
def call_with_requests():
    """不用任何 SDK，手动拼请求，重点看 Authorization 头。"""
    import requests

    url = f"{DEEPSEEK_BASE_URL}/v1/chat/completions"

    # 鉴权就发生在这里：把 key 放进 Authorization 头
    headers = {
        "Authorization": f"Bearer {API_KEY}",  # ← 核心：Bearer Token 鉴权
        "Content-Type": "application/json",
    }

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "user", "content": "你好，用一句话证明你收到了我的请求。"}
        ],
        "temperature": 0.5,
    }
    print("[requests] payload：", payload)

    r = requests.post(url, headers=headers, json=payload, timeout=30)
    r.raise_for_status()  # 非 2xx 会抛异常（如 401 表示 key 无效）
    data = r.json()
    print("[requests] 回复：", data["choices"][0]["message"]["content"])
    print("[requests] 用量：", data.get("usage"))


if __name__ == "__main__":
    print("=== DeepSeek 调用 Demo ===\n")

    print("--- 方式一：openai SDK ---")
    call_with_openai_sdk()

    print("\n--- 方式二：裸 requests（看鉴权头）---")
    call_with_requests()

    print("\n--- 方式一（流式）---")
    call_with_openai_stream()
