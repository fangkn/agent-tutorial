"""现代状态 API Demo：客户端自管历史与上一轮响应 ID。

默认运行不需要 API Key、网络或第三方依赖：

    python3 source/stateful_api_demo.py
    python3 source/stateful_api_demo.py --mode previous-response-id

脚本使用内存中的 MockStatefulProvider 模拟供应商。它不会调用真实模型，
也不会执行工具或写入数据库；目标是观察应用每一轮实际发送了什么，以及
上一轮响应 ID 丢失后为什么仍需要本地历史来恢复。
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, TextIO


class Role(str, Enum):
    """消息在对话中的角色。"""

    USER = "user"
    ASSISTANT = "assistant"


class ProviderStateNotFoundError(LookupError):
    """供应商无法找到上一轮响应 ID 时抛出的明确错误。"""


@dataclass(frozen=True)
class ConversationItem:
    """一条有类型的对话项目；真实接口还可能包含工具调用和工具结果。"""

    role: Role
    content: str


@dataclass(frozen=True)
class ProviderRequest:
    """供 Demo 观察的请求快照，不包含任何真实网络请求。"""

    input_item_count: int
    previous_response_id: str | None
    resolved_context_count: int


@dataclass(frozen=True)
class ProviderResponse:
    """Mock 供应商返回的响应 ID 和带类型的输出项目。"""

    response_id: str
    output_items: tuple[ConversationItem, ...]


@dataclass
class ClientManagedConversation:
    """应用自己保存完整历史，并在每一轮发送全部所需项目。"""

    history: list[ConversationItem] = field(default_factory=list)


@dataclass
class PreviousResponseConversation:
    """应用保存上一轮响应 ID，同时保留本地恢复所需的最小历史。"""

    task_id: str
    history: list[ConversationItem] = field(default_factory=list)
    last_response_id: str | None = None
    recovery_count: int = 0


@dataclass(frozen=True)
class TurnResult:
    """一次发送后的结果，明确标记是否因引用失效而走了恢复路径。"""

    response: ProviderResponse
    used_local_recovery: bool


class MockStatefulProvider:
    """用内存模拟“供应商通过上一轮响应 ID 找回历史”的行为。"""

    def __init__(self) -> None:
        self._history_by_response_id: dict[str, tuple[ConversationItem, ...]] = {}
        self._next_response_number = 1
        self.requests: list[ProviderRequest] = []

    def create(
        self,
        input_items: Iterable[ConversationItem],
        *,
        previous_response_id: str | None = None,
    ) -> ProviderResponse:
        """创建一轮 mock 响应，并记录应用发送的项目数量和续接 ID。"""

        sent_items = tuple(input_items)
        previous_history: tuple[ConversationItem, ...] = ()
        if previous_response_id is not None:
            try:
                previous_history = self._history_by_response_id[previous_response_id]
            except KeyError as exc:
                raise ProviderStateNotFoundError(
                    f"供应商找不到上一轮响应 ID：{previous_response_id}"
                ) from exc

        resolved_context = previous_history + sent_items
        self.requests.append(
            ProviderRequest(
                input_item_count=len(sent_items),
                previous_response_id=previous_response_id,
                resolved_context_count=len(resolved_context),
            )
        )

        # 用确定性的文本代替真实模型，保证每次运行都能观察到同一条数据流。
        latest_user_text = next(
            item.content
            for item in reversed(resolved_context)
            if item.role is Role.USER
        )
        output = ConversationItem(
            role=Role.ASSISTANT,
            content=(
                f"已收到“{latest_user_text}”；"
                f"本轮服务端用于生成回复的上下文共有 {len(resolved_context)} 条项目。"
            ),
        )
        response_id = f"resp_{self._next_response_number}"
        self._next_response_number += 1
        self._history_by_response_id[response_id] = resolved_context + (output,)
        return ProviderResponse(response_id=response_id, output_items=(output,))

    def forget(self, response_id: str) -> None:
        """模拟保留期到期或删除请求，使旧引用无法再续接。"""

        self._history_by_response_id.pop(response_id, None)


def user_message(text: str) -> ConversationItem:
    """创建用户输入，避免在业务函数里散落 role 字符串。"""

    return ConversationItem(role=Role.USER, content=text)


def send_with_client_history(
    provider: MockStatefulProvider,
    conversation: ClientManagedConversation,
    text: str,
) -> TurnResult:
    """客户端自管模式：每轮都发送本地保存的完整历史。"""

    conversation.history.append(user_message(text))
    # 这里把全部历史发送给供应商；应用因此不依赖 previous_response_id。
    response = provider.create(conversation.history)
    conversation.history.extend(response.output_items)
    return TurnResult(response=response, used_local_recovery=False)


def send_with_previous_response_id(
    provider: MockStatefulProvider,
    conversation: PreviousResponseConversation,
    text: str,
) -> TurnResult:
    """响应 ID 模式：正常时只发送新输入，失效时从本地历史恢复。"""

    new_item = user_message(text)
    # 先写入本地恢复记录。真实系统还要给该用户回合分配幂等 ID，
    # 防止网络超时后重复提交同一条消息。
    conversation.history.append(new_item)

    try:
        response = provider.create(
            (new_item,),
            previous_response_id=conversation.last_response_id,
        )
        used_local_recovery = False
    except ProviderStateNotFoundError:
        # 旧 ID 已不可用时，不能无限重试它。用本地保存的 typed items
        # 发起新的无状态请求，并把新的响应 ID 覆盖到应用记录中。
        response = provider.create(conversation.history)
        conversation.recovery_count += 1
        used_local_recovery = True

    conversation.history.extend(response.output_items)
    conversation.last_response_id = response.response_id
    return TurnResult(response=response, used_local_recovery=used_local_recovery)


def run_client_history_example() -> tuple[ClientManagedConversation, MockStatefulProvider]:
    """运行两轮客户端自管历史示例，返回状态供 CLI 和测试检查。"""

    # 模拟供应商：只在内存中保存响应 ID 对应的上下文，绝不访问真实模型或网络。
    provider = MockStatefulProvider()
    # 模拟应用自己的对话记录：history 由客户端保存，并在每一轮主动发送给 provider。
    conversation = ClientManagedConversation()
    send_with_client_history(provider, conversation, "订单 A-100 显示重复扣款。")
    send_with_client_history(provider, conversation, "请只给出下一步排查建议。")
    return conversation, provider


def run_previous_response_id_example(
    *,
    simulate_loss: bool,
) -> tuple[PreviousResponseConversation, MockStatefulProvider, tuple[TurnResult, ...]]:
    """运行响应 ID 续接示例；可选择模拟上一轮 ID 被删除。"""

    provider = MockStatefulProvider()
    conversation = PreviousResponseConversation(task_id="task_123")
    results = [
        send_with_previous_response_id(provider, conversation, "订单 A-100 显示重复扣款。"),
        send_with_previous_response_id(provider, conversation, "请只给出下一步排查建议。"),
    ]

    if simulate_loss:
        # 这里故意让 provider 忘掉当前 ID，模拟保留期到期或用户删除。
        provider.forget(conversation.last_response_id or "")
        results.append(
            send_with_previous_response_id(
                provider,
                conversation,
                "补充：支付流水号相同。",
            )
        )
    return conversation, provider, tuple(results)


def render_request_log(
    title: str,
    provider: MockStatefulProvider,
    output: TextIO,
) -> None:
    """把已记录的请求快照打印为读者可观察的对比结果。"""

    print(f"\n=== {title} ===", file=output)
    for number, request in enumerate(provider.requests, start=1):
        previous_id = request.previous_response_id or "无（本轮不续接）"
        print(f"第 {number} 轮：", file=output)
        print(f"  应用发送项目数：{request.input_item_count}", file=output)
        print(f"  上一轮响应 ID：{previous_id}", file=output)
        print(f"  服务端最终可见上下文项目数：{request.resolved_context_count}", file=output)


def render_client_history_example(output: TextIO) -> None:
    """渲染客户端自管历史的观察结果。"""

    conversation, provider = run_client_history_example()
    render_request_log("模式一：客户端自管历史", provider, output)
    print(f"本地历史项目数：{len(conversation.history)}", file=output)
    print("观察：第二轮把前两轮产生的项目再次发送给了供应商。", file=output)


def render_previous_response_id_example(
    output: TextIO,
    *,
    simulate_loss: bool,
) -> None:
    """渲染响应 ID 续接及可选的本地恢复过程。"""

    conversation, provider, results = run_previous_response_id_example(
        simulate_loss=simulate_loss
    )
    render_request_log("模式二：应用管理上一轮响应 ID", provider, output)
    print(f"应用当前保存的上一轮响应 ID：{conversation.last_response_id}", file=output)
    print(f"本地恢复次数：{conversation.recovery_count}", file=output)
    if any(result.used_local_recovery for result in results):
        print("观察：旧 ID 已失效，第三轮改用本地历史重建上下文。", file=output)
    else:
        print("观察：正常续接时，第二轮只发送新输入和上一轮响应 ID。", file=output)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """解析 CLI 参数。"""

    parser = argparse.ArgumentParser(description="比较客户端自管历史与上一轮响应 ID。")
    parser.add_argument(
        "--mode",
        choices=("all", "client-history", "previous-response-id"),
        default="all",
        help="选择演示模式；默认同时运行两种模式。",
    )
    parser.add_argument(
        "--no-simulate-loss",
        action="store_true",
        help="不模拟上一轮响应 ID 丢失，方便只观察正常续接。",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """运行 CLI；默认演示两种模式和状态引用失效后的恢复。"""

    args = parse_args(argv)
    if args.mode in {"all", "client-history"}:
        render_client_history_example(sys.stdout)
    if args.mode in {"all", "previous-response-id"}:
        render_previous_response_id_example(
            sys.stdout,
            simulate_loss=not args.no_simulate_loss,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
