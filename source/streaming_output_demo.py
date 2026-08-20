"""流式输出 Demo：事件、增量、工具参数分片、结束与取消。

默认运行零依赖的 mock 模式：

    python source/streaming_output_demo.py
    python source/streaming_output_demo.py --cancel-after 5

如需连接 OpenAI 兼容的 Chat Completions 流式接口：

    export DEEPSEEK_API_KEY="sk-xxxx"
    python source/streaming_output_demo.py --mode live

live 模式只负责读取和组装流式事件，不会执行模型提出的工具调用。
工具的权限检查、真正执行、超时和审计仍然应该由应用负责。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass, field
from enum import Enum
from http.client import HTTPException
from typing import Any, Iterable, Iterator, TextIO
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class StreamStatus(str, Enum):
    """一次流式响应的生命周期状态。"""

    STARTED = "started"
    STREAMING = "streaming"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class StreamEvent:
    """已经归一化的内部流式事件。"""

    # 事件类型：例如 response.started、text.delta、usage、error。
    type: str
    # 文本增量；每次只是一小段，所有片段按顺序拼接后才是完整文本。
    delta: str = ""
    # 工具调用的唯一 ID，用来把多个参数片段归到同一次调用。
    call_id: str | None = None
    # 工具名称，例如 get_weather；通常只在工具调用开始事件中出现。
    tool_name: str | None = None
    # 工具参数的 JSON 片段；不能单独解析，要等同一个 call_id 的片段收齐。
    arguments_delta: str = ""
    # 模型结束本轮生成的原因，例如 stop 或 tool_calls。
    finish_reason: str | None = None
    # token 用量等计量信息，通常在流接近结束时出现；不同供应商字段可能不同。
    usage: dict[str, Any] | None = None
    # 规范化后的错误信息；正常事件没有错误，所以允许为空。
    error: str | None = None


@dataclass
class StreamAccumulator:
    """累积流式事件，直到可以安全地得到完整结果。"""

    # 文本和工具参数都先保存为片段，不能看到一个 chunk 就当成最终结果。
    status: StreamStatus = StreamStatus.STARTED
    text_parts: list[str] = field(default_factory=list)
    tool_names: dict[str, str] = field(default_factory=dict)
    tool_argument_parts: dict[str, list[str]] = field(default_factory=dict)
    usage: dict[str, Any] | None = None
    finish_reason: str | None = None
    error: str | None = None
    duplicate_completions: int = 0

    def consume(self, event: StreamEvent) -> None:
        """消费一个事件；文本和工具参数只在完整生命周期内结算。"""

        # 这里按事件类型显式分流，避免把 tool call、usage 或 error 误当成文本。
        if event.type == "response.started":
            if self.status == StreamStatus.STARTED:
                return

        if event.type == "text.delta":
            self._mark_streaming()
            self.text_parts.append(event.delta)
            return

        if event.type == "tool_call.started":
            self._mark_streaming()
            if not event.call_id:
                raise ValueError("tool_call.started 缺少 call_id")
            self.tool_names[event.call_id] = event.tool_name or "unknown_tool"
            self.tool_argument_parts.setdefault(event.call_id, [])
            return

        if event.type == "tool_args.delta":
            self._mark_streaming()
            if not event.call_id:
                raise ValueError("tool_args.delta 缺少 call_id")
            self.tool_argument_parts.setdefault(event.call_id, []).append(
                event.arguments_delta
            )
            return

        if event.type == "tool_args.done":
            return

        if event.type == "response.finish":
            self.finish_reason = event.finish_reason
            return

        if event.type == "usage":
            self.usage = event.usage or {}
            return

        if event.type == "response.completed":
            # 完成事件只允许第一次改变生命周期；重复事件不能重复结算或重复通知用户。
            if self.status in {
                StreamStatus.COMPLETED,
                StreamStatus.FAILED,
                StreamStatus.CANCELLED,
            }:
                self.duplicate_completions += 1
                return
            self.status = StreamStatus.COMPLETED
            return

        if event.type == "error":
            if self.status == StreamStatus.COMPLETED:
                return
            self.status = StreamStatus.FAILED
            self.error = event.error or "unknown stream error"
            return

        if event.type == "response.cancelled":
            if self.status == StreamStatus.COMPLETED:
                return
            self.status = StreamStatus.CANCELLED
            self.error = event.error or "cancelled by user"
            return

        # 未知事件不能让主循环静默丢失；调用方会把它打印出来。

    def cancel(self, reason: str = "cancelled by user") -> None:
        """把当前流标记为取消，模拟关闭上游连接后的最终状态。"""

        if self.status not in {
            StreamStatus.COMPLETED,
            StreamStatus.FAILED,
            StreamStatus.CANCELLED,
        }:
            self.status = StreamStatus.CANCELLED
            self.error = reason

    def parsed_tool_arguments(self) -> dict[str, Any]:
        """只在参数分片收齐后解析 JSON；不完整参数会抛出明确错误。"""

        parsed: dict[str, Any] = {}
        for call_id, parts in self.tool_argument_parts.items():
            # JSON 可能跨多个 SSE 事件，拼接完成后再解析，才能避免半截 JSON 错误。
            raw = "".join(parts)
            parsed[call_id] = json.loads(raw)
        return parsed

    def text(self) -> str:
        return "".join(self.text_parts)

    def _mark_streaming(self) -> None:
        if self.status == StreamStatus.STARTED:
            self.status = StreamStatus.STREAMING


def mock_events() -> Iterator[StreamEvent]:
    """产生故意被切碎的事件，展示不能把每个 chunk 当完整答案解析。"""

    # mock 模式让读者不需要 API Key，也能重复观察每一种边界事件。
    yield StreamEvent("response.started")
    yield StreamEvent("text.delta", delta="流式输出")
    yield StreamEvent("text.delta", delta="是一串有顺序的事件，")
    yield StreamEvent("text.delta", delta="不能把每个片段都当成完整答案。")

    yield StreamEvent(
        "tool_call.started",
        call_id="call_weather_1",
        tool_name="get_weather",
    )
    # 这些片段拼起来才是完整 JSON；任意一个片段单独解析都可能失败。
    for fragment in ('{"city"', ':"北京",', '"unit"', ':"celsius"}'):
        yield StreamEvent(
            "tool_args.delta",
            call_id="call_weather_1",
            arguments_delta=fragment,
        )
    yield StreamEvent("tool_args.done", call_id="call_weather_1")
    yield StreamEvent(
        "usage",
        usage={"prompt_tokens": 18, "completion_tokens": 16, "total_tokens": 34},
    )
    yield StreamEvent("response.finish", finish_reason="tool_calls")
    yield StreamEvent("response.completed")
    # 用重复结束事件验证 finalize 只结算一次。
    yield StreamEvent("response.completed")


def openai_compatible_events(
    *,
    base_url: str,
    api_key: str,
    model: str,
    prompt: str,
    timeout: float = 60.0,
) -> Iterator[StreamEvent]:
    """读取 OpenAI 兼容 Chat Completions SSE，并转换成内部事件。"""

    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "你是一个简洁的流式输出演示助手。",
            },
            {"role": "user", "content": prompt},
        ],
        "stream": True,
        # 部分兼容接口会把 token 用量放在最后一个普通 chunk 中；不支持时可移除该字段。
        "stream_options": {"include_usage": True},
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "description": "查询城市天气。仅生成调用参数，不要假装已经调用成功。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "city": {"type": "string"},
                            "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]},
                        },
                        "required": ["city", "unit"],
                        "additionalProperties": False,
                    },
                },
            }
        ],
    }
    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
        method="POST",
    )

    try:
        response = urlopen(request, timeout=timeout)
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"上游 HTTP {exc.code}: {body}") from exc
    except (URLError, HTTPException, TimeoutError) as exc:
        raise RuntimeError(f"连接上游失败: {exc}") from exc

    try:
        yield StreamEvent("response.started")
        # 工具调用后续的参数 chunk 可能没有重复发送 id，只能按 tool index 记住映射。
        pending_tool_ids: dict[int, str] = {}
        for raw_line in response:
            line = raw_line.decode("utf-8", errors="replace").strip()
            # SSE 由 data: 行组成；空行只是事件分隔符，不是业务数据。
            if not line or not line.startswith("data:"):
                continue

            data = line.removeprefix("data:").strip()
            if data == "[DONE]":
                # [DONE] 只表示上游已经结束；真正的完整文本和工具参数此前已累积完成。
                yield StreamEvent("response.completed")
                return

            try:
                chunk = json.loads(data)
            except json.JSONDecodeError as exc:
                yield StreamEvent("error", error=f"SSE data 不是合法 JSON: {exc}")
                return

            if "error" in chunk:
                yield StreamEvent("error", error=str(chunk["error"]))
                return

            if chunk.get("usage"):
                yield StreamEvent("usage", usage=chunk["usage"])

            for choice in chunk.get("choices", []):
                index = int(choice.get("index", 0))
                delta = choice.get("delta") or {}
                content = delta.get("content")
                if content:
                    yield StreamEvent("text.delta", delta=content)

                for tool_call in delta.get("tool_calls") or []:
                    tool_index = int(tool_call.get("index", 0))
                    function = tool_call.get("function") or {}
                    call_id = tool_call.get("id") or pending_tool_ids.get(tool_index)
                    if not call_id:
                        call_id = f"tool_index_{tool_index}"
                    pending_tool_ids[tool_index] = call_id

                    if function.get("name"):
                        yield StreamEvent(
                            "tool_call.started",
                            call_id=call_id,
                            tool_name=function["name"],
                        )
                    if function.get("arguments"):
                        yield StreamEvent(
                            "tool_args.delta",
                            call_id=call_id,
                            arguments_delta=function["arguments"],
                        )

                finish_reason = choice.get("finish_reason")
                if finish_reason:
                    yield StreamEvent(
                        "response.finish", finish_reason=finish_reason
                    )
    finally:
        response.close()


def render_event(event: StreamEvent, output: TextIO) -> None:
    """把事件渲染给人看；业务代码应消费结构化事件而不是依赖这段文字。"""

    # 终端输出只是观察手段；生产代码应把 StreamEvent 交给 UI、工具执行器或计量模块。
    if event.type == "text.delta":
        print(event.delta, end="", flush=True, file=output)
    elif event.type == "tool_call.started":
        print(
            f"\n[tool call] {event.tool_name}  call_id={event.call_id}",
            file=output,
        )
    elif event.type == "tool_args.delta":
        print(f"[tool args delta] {event.arguments_delta!r}", file=output)
    elif event.type == "response.finish":
        print(f"\n[finish] reason={event.finish_reason}", file=output)
    elif event.type == "usage":
        print(f"[usage] {event.usage}", file=output)
    elif event.type == "error":
        print(f"[error] {event.error}", file=output)
    elif event.type == "response.cancelled":
        print(f"[cancelled] {event.error}", file=output)
    elif event.type not in {"response.started", "tool_args.done", "response.completed"}:
        print(f"[unknown event] {event.type}", file=output)


def run_stream(
    events: Iterable[StreamEvent],
    *,
    delay: float = 0.0,
    cancel_after: int | None = None,
    output: TextIO = sys.stdout,
) -> StreamAccumulator:
    """运行事件循环，支持按事件数模拟取消和 Ctrl-C 取消。"""

    accumulator = StreamAccumulator()
    try:
        for event_number, event in enumerate(events, start=1):  # 给每个事件自动编号。
            # 取消不仅停止打印，还要让调用方关闭上游连接并停止后续副作用工具。
            if cancel_after is not None and event_number == cancel_after:
                accumulator.cancel(f"demo cancelled before event #{event_number}")
                print(
                    f"\n[cancelled] 在第 {event_number} 个事件前取消，应该同时关闭上游连接。",
                    file=output,
                )
                break

            accumulator.consume(event)
            render_event(event, output)
            # failed/cancelled 都是终态；继续消费可能导致错误被覆盖或副作用继续发生。
            if accumulator.status in {
                StreamStatus.FAILED,
                StreamStatus.CANCELLED,
            }:
                break
            if delay > 0:
                time.sleep(delay)
    except KeyboardInterrupt:
        accumulator.cancel("Ctrl-C interrupted the stream")
        print("\n[cancelled] 收到 Ctrl-C，已停止消费流。", file=output)

    print(f"\n[status] {accumulator.status.value}", file=output)
    if accumulator.text():
        print(f"[完整文本] {accumulator.text()}", file=output)

    for call_id, parts in accumulator.tool_argument_parts.items():
        raw = "".join(parts)
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            print(f"[工具参数不完整] call_id={call_id}: {exc}", file=output)
        else:
            print(f"[完整工具参数] call_id={call_id}: {parsed}", file=output)

    if accumulator.usage:
        print(f"[最终用量] {accumulator.usage}", file=output)
    if accumulator.duplicate_completions:
        print(
            f"[防重复结束] 忽略 {accumulator.duplicate_completions} 个重复完成事件。",
            file=output,
        )
    if accumulator.error:
        print(f"[原因] {accumulator.error}", file=output)
    return accumulator


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="流式输出事件处理 Demo")
    parser.add_argument(
        "--mode",
        choices=("mock", "live"),
        default="mock",
        help="mock 零依赖演示；live 连接 OpenAI 兼容接口（默认：mock）",
    )
    parser.add_argument(
        "--cancel-after",
        type=int,
        help="在第 N 个事件前模拟取消，用于测试取消收敛",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.08,
        help="mock 模式每个事件的间隔秒数（默认：0.08）",
    )
    parser.add_argument(
        "--base-url",
        default=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"),
        help="live 模式的 API 根地址（默认读取 DEEPSEEK_BASE_URL）",
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("DEEPSEEK_API_KEY"),
        help="live 模式的 API key（默认读取 DEEPSEEK_API_KEY）",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        help="live 模式的模型名（默认：deepseek-chat）",
    )
    parser.add_argument(
        "--prompt",
        default="请先解释流式输出是什么；如果需要实时天气，请提出 get_weather 工具调用。",
        help="live 模式发送给模型的用户问题",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    print(args)
    if args.mode == "mock":
        events: Iterable[StreamEvent] = mock_events()
        run_stream(events, delay=max(args.delay, 0.0), cancel_after=args.cancel_after)
        return 0

    if not args.api_key:
        print(
            "live 模式需要 API key。请设置 DEEPSEEK_API_KEY，或改用默认的 --mode mock。",
            file=sys.stderr,
        )
        return 2

    try:
        events = openai_compatible_events(
            base_url=args.base_url,
            api_key=args.api_key,
            model=args.model,
            prompt=args.prompt,
        )
        run_stream(events, cancel_after=args.cancel_after)
    except RuntimeError as exc:
        print(f"[live failed] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
