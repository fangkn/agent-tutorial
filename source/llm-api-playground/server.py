#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLM API 协议切换 · 实战 Playground 服务端（Python / 零依赖，仅标准库）

- GET  /           返回 public/index.html（前端单界面切换页）
- POST /api/call   非流式：接收 {provider, model, system, user, messages,
                     temperature, max_tokens}，按所选 provider 序列化并代理调用，
                     返回该提供商的 请求(已掩码) / 响应。
- POST /api/stream 流式（SSE）：同上请求体，自动加 stream:true，把上游流式
                     事件逐行转发给浏览器（先送一条 __meta__ 请求信息事件）；
                     浏览器中断（AbortController）时关闭上游。无 key 时给演示流。

运行：
    python3 server.py            # 默认 http://localhost:3000
    PORT=8080 python3 server.py  # 自定义端口
可选：cp .env.example .env 并填入 OPENAI_API_KEY / ANTHROPIC_API_KEY /
      DEEPSEEK_API_KEY，以及可选的 *_BASE_URL（自定义代理 / 兼容端点）。
"""
import json
import os
import re
import time
from datetime import datetime
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def log(*args):
    """带时间戳的终端日志（flush 保证实时可见）。"""
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}]", *args, flush=True)


def mask_key(v):
    """掩码显示 key：露出前 7 位 + 后 4 位，中间打码，避免明文泄露。"""
    if not v:
        return ""
    if len(v) <= 11:
        return v[:2] + "••••"
    return v[:7] + "••••" + v[-4:]


ROOT = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(ROOT, "public", "index.html")
PORT = int(os.environ.get("PORT", "3000"))
DEFAULT_OPENAI = "gpt-4o-mini"
DEFAULT_ANTHROPIC = "claude-3-5-sonnet-latest"
DEFAULT_DEEPSEEK = "deepseek-chat"
# API 基地址（可配置为代理 / 兼容端点 / Azure 等）
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
ANTHROPIC_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
KEY_ENV = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}


def load_env():
    """极简 .env 加载：仅当环境变量未设置时写入，不覆盖已有环境值。"""
    try:
        with open(os.path.join(ROOT, ".env"), encoding="utf-8") as f:
            for line in f:
                m = re.match(r"^\s*([\w.-]+)\s*=\s*(.*)\s*$", line)
                if m and m.group(1) not in os.environ:
                    v = m.group(2)
                    if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                        v = v[1:-1]
                    os.environ[m.group(1)] = v
    except FileNotFoundError:
        pass


# ---------------- 协议适配器：统一内部表示 -> 各家请求 ----------------

def build_openai_style(base_url, api_key, model, system, messages, temperature, max_tokens):
    """OpenAI 兼容协议通用构建器（OpenAI / DeepSeek 共用）。"""
    chat = []
    if system:
        chat.append({"role": "system", "content": system})
    for m in messages:
        if m.get("role") == "tool_result":
            chat.append({"role": "tool", "tool_call_id": m.get("tool_call_id"), "content": m.get("content")})
        elif m.get("role") == "assistant" and m.get("tool_calls"):
            chat.append({
                "role": "assistant",
                "content": m.get("content"),
                "tool_calls": [{
                    "id": tc["id"],
                    "type": "function",
                    "function": {"name": tc["name"], "arguments": json.dumps(tc.get("args", {}), ensure_ascii=False)},
                } for tc in m["tool_calls"]],
            })
        else:
            chat.append({"role": m.get("role"), "content": m.get("content")})
    return {
        "method": "POST",
        "url": base_url + "/chat/completions",
        "headers": {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
        },
        "body": {"model": model, "messages": chat, "temperature": temperature, "max_tokens": max_tokens},
    }


def to_openai(model, system, messages, temperature, max_tokens):
    return build_openai_style(OPENAI_BASE_URL, os.environ.get("OPENAI_API_KEY", ""),
                              model, system, messages, temperature, max_tokens)


def to_deepseek(model, system, messages, temperature, max_tokens):
    return build_openai_style(DEEPSEEK_BASE_URL, os.environ.get("DEEPSEEK_API_KEY", ""),
                              model, system, messages, temperature, max_tokens)


def to_anthropic(model, system, messages, temperature, max_tokens):
    out = []
    for m in messages:
        if m.get("role") == "tool_result":
            out.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": m.get("tool_call_id"), "content": m.get("content")}
            ]})
        elif m.get("role") == "assistant" and m.get("tool_calls"):
            content = []
            if m.get("content"):
                content.append({"type": "text", "text": m["content"]})
            for tc in m["tool_calls"]:
                content.append({"type": "tool_use", "id": tc["id"], "name": tc["name"], "input": tc.get("args", {})})
            out.append({"role": "assistant", "content": content})
        else:
            out.append({"role": m.get("role"), "content": m.get("content")})
    body = {"model": model, "max_tokens": max_tokens or 1024, "messages": out}
    if system:
        body["system"] = system
    if temperature is not None:
        body["temperature"] = temperature
    return {
        "method": "POST",
        "url": ANTHROPIC_BASE_URL + "/messages",
        "headers": {
            "Content-Type": "application/json",
            "x-api-key": os.environ.get("ANTHROPIC_API_KEY", ""),
            "anthropic-version": "2023-06-01",
        },
        "body": body,
    }


def mask_headers(h):
    """返回展示用的副本，密钥值掩码，避免泄露到前端。"""
    out = dict(h)
    if out.get("Authorization"):
        out["Authorization"] = "Bearer •••••• (已隐藏)"
    if out.get("x-api-key"):
        out["x-api-key"] = "•••••• (已隐藏)"
    return out


def mock_response(provider):
    """无 API Key 时返回的模拟响应，仅用于展示协议结构。"""
    if provider == "openai":
        return {
            "status": 200, "ok": True,
            "body": {
                "id": "chatcmpl-demo", "object": "chat.completion", "model": "gpt-4o-mini",
                "choices": [{"index": 0,
                             "message": {"role": "assistant",
                                         "content": "[演示] 这是 OpenAI 协议的示例回复。请配置 OPENAI_API_KEY 后获得真实回复。"},
                             "finish_reason": "stop"}],
            },
            "text": "[演示] 这是 OpenAI 协议的示例回复。请配置 OPENAI_API_KEY 后获得真实回复。",
        }
    if provider == "anthropic":
        return {
            "status": 200, "ok": True,
            "body": {
                "id": "msg_demo", "type": "message", "role": "assistant", "model": "claude-3-5-sonnet-latest",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "[演示] 这是 Anthropic 协议的示例回复。请配置 ANTHROPIC_API_KEY 后获得真实回复。"}],
            },
            "text": "[演示] 这是 Anthropic 协议的示例回复。请配置 ANTHROPIC_API_KEY 后获得真实回复。",
        }
    # deepseek（OpenAI 兼容协议）
    return {
        "status": 200, "ok": True,
        "body": {
            "id": "chatcmpl-demo", "object": "chat.completion", "model": "deepseek-chat",
            "choices": [{"index": 0,
                         "message": {"role": "assistant",
                                     "content": "[演示] 这是 DeepSeek（OpenAI 兼容）协议的示例回复。请配置 DEEPSEEK_API_KEY 后获得真实回复。"},
                         "finish_reason": "stop"}],
        },
        "text": "[演示] 这是 DeepSeek 协议的示例回复。请配置 DEEPSEEK_API_KEY 后获得真实回复。",
    }


def extract_text(body):
    if isinstance(body, dict):
        choices = body.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            return choices[0].get("message", {}).get("content", "") or ""
        content = body.get("content")
        if isinstance(content, list):
            return "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return ""


def call_provider(provider, req_spec):
    KEY_ENV = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "deepseek": "DEEPSEEK_API_KEY"}
    key_env = KEY_ENV.get(provider, "OPENAI_API_KEY")
    has_key = bool(os.environ.get(key_env))
    display = {"method": req_spec["method"], "url": req_spec["url"],
               "headers": mask_headers(req_spec["headers"]), "body": req_spec["body"]}
    if not has_key:
        return {"demo": True, "provider": provider, "request": display,
                "response": mock_response(provider),
                "error": key_env + " 未配置，进入演示模式（未发起真实请求）。"}
    try:
        data = json.dumps(req_spec["body"], ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(req_spec["url"], data=data, method="POST", headers=req_spec["headers"])
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            status = resp.status
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = raw
            return {"demo": False, "provider": provider, "request": display,
                    "response": {"status": status, "ok": 200 <= status < 300,
                                 "body": body, "text": extract_text(body)}}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = raw
        return {"demo": False, "provider": provider, "request": display,
                "response": {"status": e.code, "ok": False, "body": body, "text": ""},
                "error": None}
    except Exception as e:  # 网络错误等
        return {"demo": False, "provider": provider, "request": display, "response": None, "error": str(e)}


def parse_payload(payload):
    """解析前端 payload 并构建对应协议的请求。返回 (provider, model, req_spec, 消息数)。"""
    provider = payload.get("provider", "openai")
    if provider not in ("openai", "anthropic", "deepseek"):
        raise ValueError("provider 必须是 openai / anthropic / deepseek")
    system = payload.get("system", "")
    user = payload.get("user", "")
    history = payload.get("messages") or []
    if not isinstance(history, list):
        history = []
    messages = list(history) + [{"role": "user", "content": user}]
    temperature = payload.get("temperature", 0.7)
    max_tokens = payload.get("max_tokens", 512)
    if provider == "openai":
        model = payload.get("model") or DEFAULT_OPENAI
        req = to_openai(model, system, messages, temperature, max_tokens)
    elif provider == "anthropic":
        model = payload.get("model") or DEFAULT_ANTHROPIC
        req = to_anthropic(model, system, messages, temperature, max_tokens)
    else:  # deepseek
        model = payload.get("model") or DEFAULT_DEEPSEEK
        req = to_deepseek(model, system, messages, temperature, max_tokens)
    return provider, model, req, len(messages)


def demo_stream(provider):
    """无 API Key 时模拟的 SSE 流（按各家格式逐 token 推送，便于演示与测试中断）。"""
    text = "[演示] 这是流式输出的逐 token 渲染示例。每个小片段都作为一条 SSE 事件推送，浏览器边收边显示；配置真实 key 后即为真实流式。"
    if provider == "anthropic":
        yield b'event: message_start\ndata: {"type":"message_start"}\n\n'
        for ch in text:
            d = json.dumps({"type": "content_block_delta", "delta": {"type": "text_delta", "text": ch}}, ensure_ascii=False).encode("utf-8")
            yield b"event: content_block_delta\ndata: " + d + b"\n\n"
            time.sleep(0.03)
        yield b'event: message_stop\ndata: {"type":"message_stop"}\n\n'
    else:  # openai / deepseek 同格式
        for ch in text:
            d = json.dumps({"choices": [{"index": 0, "delta": {"content": ch}}]}, ensure_ascii=False).encode("utf-8")
            yield b"data: " + d + b"\n\n"
            time.sleep(0.03)
        yield b"data: [DONE]\n\n"


# ---------------- HTTP 服务 ----------------

class Handler(BaseHTTPRequestHandler):
    
    def _send_json(self, code, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            try:
                with open(HTML_PATH, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except FileNotFoundError:
                self.send_error(404, "index.html not found")
        else:
            self.send_error(404)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8", "replace")
        try:
            return json.loads(raw), None
        except json.JSONDecodeError:
            return None, "JSON 解析失败"

    def do_POST(self):
        if self.path == "/api/call":
            payload, err = self._read_json_body()
            if err:
                return self._send_json(400, {"error": err})
            try:
                provider, model, req, n = parse_payload(payload)
            except ValueError as e:
                return self._send_json(400, {"error": str(e)})
            log(f"→ POST /api/call  provider={provider}  model={model}  msgs={n}")
            t0 = datetime.now()
            res = call_provider(provider, req)
            dt = (datetime.now() - t0).total_seconds()
            mode = "演示" if res.get("demo") else "真实"
            resp = res.get("response") or {}
            status = resp.get("status", "-")
            mark = "✓" if resp.get("ok") else "✗"
            err = res.get("error")
            if err:
                log(f"← {mode}   provider={provider}  model={model}  HTTP {status} {mark}  ({dt:.2f}s)  错误: {err}")
            else:
                log(f"← {mode}   provider={provider}  model={model}  HTTP {status} {mark}  ({dt:.2f}s)")
            self._send_json(200, res)
        elif self.path == "/api/stream":
            self._handle_stream()
        else:
            self.send_error(404)

    def _handle_stream(self):
        """流式（SSE）：把上游流式响应逐行转发给浏览器，支持客户端中断。"""
        payload, err = self._read_json_body()
        if err:
            return self._send_json(400, {"error": err})
        try:
            provider, model, req, n = parse_payload(payload)
        except ValueError as e:
            return self._send_json(400, {"error": str(e)})
        log(f"→ POST /api/stream  provider={provider}  model={model}  msgs={n}")
        req["body"]["stream"] = True  # 开启流式
        has_key = bool(os.environ.get(KEY_ENV[provider]))
        source = None
        closer = None
        if has_key:
            data = json.dumps(req["body"], ensure_ascii=False).encode("utf-8")
            ureq = urllib.request.Request(req["url"], data=data, method="POST", headers=req["headers"])
            try:
                source = urllib.request.urlopen(ureq, timeout=120)
                closer = source
            except urllib.error.HTTPError as e:
                raw = e.read().decode("utf-8", "replace")
                log(f"← 流式   provider={provider}  model={model}  上游 HTTP {e.code} ✗")
                return self._send_json(e.code, {"error": f"上游返回 {e.code}", "detail": raw})
            except Exception as e:
                log(f"← 流式   provider={provider}  model={model}  连接失败: {e}")
                return self._send_json(502, {"error": str(e)})
        else:
            source = demo_stream(provider)  # 演示流
        # 发送 SSE 响应头
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")  # 关闭代理缓冲
        self.send_header("Connection", "close")
        self.end_headers()
        # 先发一条 __meta__ 事件，让前端展示请求（method/url/headers 掩码/body）
        meta = {"__meta__": True, "demo": not has_key, "provider": provider,
                "request": {"method": req["method"], "url": req["url"],
                            "headers": mask_headers(req["headers"]), "body": req["body"]}}
        t0 = datetime.now()
        nchunks = 0
        try:
            self.wfile.write(("data: " + json.dumps(meta, ensure_ascii=False) + "\n\n").encode("utf-8"))
            self.wfile.flush()
            for raw in source:
                self.wfile.write(raw)
                self.wfile.flush()
                nchunks += 1
        except (BrokenPipeError, ConnectionResetError):
            log(f"← 流式   provider={provider}  model={model}  客户端中断（已停止上游）")
            return
        except Exception as e:
            log(f"← 流式   provider={provider}  model={model}  上游读取异常: {e}")
        finally:
            if closer:
                try:
                    closer.close()
                except Exception:
                    pass
        dt = (datetime.now() - t0).total_seconds()
        mode = "真实" if has_key else "演示"
        log(f"← 流式   provider={provider}  model={model}  [{mode}] 完成  chunks={nchunks}  ({dt:.2f}s)")

    def log_message(self, fmt, *args):
        log(f"{self.address_string()} {fmt % args}")


if __name__ == "__main__":
    load_env()
    log("LLM API 协议切换 Playground 启动")
    log(f"  监听地址 : http://0.0.0.0:{PORT}  (本机访问 http://localhost:{PORT})")
    for name, env, url in (("OpenAI", "OPENAI_API_KEY", OPENAI_BASE_URL),
                           ("Anthropic", "ANTHROPIC_API_KEY", ANTHROPIC_BASE_URL),
                           ("DeepSeek", "DEEPSEEK_API_KEY", DEEPSEEK_BASE_URL)):
        v = os.environ.get(env, "")
        if v:
            log(f"  {name:<9}: 已配置(真实调用)  key={mask_key(v)} (len={len(v)})  base={url}")
        else:
            log(f"  {name:<9}: 未配置(演示模式)  base={url}")
    log("按 Ctrl+C 停止")
    try:
        ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        log("已停止")
