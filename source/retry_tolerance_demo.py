"""最多三次的模型调用重试与容错 Demo。

默认运行零依赖的 mock 场景：

    python source/retry_tolerance_demo.py
    python source/retry_tolerance_demo.py --scenario timeout

Demo 覆盖四条路径：429 后成功、400 参数错误、持续超时达到三次上限、
以及在退避等待期间被用户取消。它不会访问真实模型服务，也不需要 API Key。

生产接入时，调用方应把真实 SDK 调用适配成 ``ModelCall``，并把客户端断开、
取消按钮或请求上下文映射到 ``cancel_event``。带副作用的请求不能只靠重试，
还需要 operation_id 和状态查询来避免重复执行。
"""

from __future__ import annotations

import argparse
import random
import threading
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Sequence


MAX_ATTEMPTS = 3


class ErrorKind(str, Enum):
    """模型调用失败的工程分类。"""

    RATE_LIMIT = "429 rate_limit"
    BAD_REQUEST = "400 bad_request"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


class CallStatus(str, Enum):
    """重试包装器最终状态。"""

    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ModelCallError(Exception):
    """可被包装器分类处理的模型调用错误。"""

    def __init__(
        self,
        kind: ErrorKind,
        message: str,
        *,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.retry_after = retry_after

    @property
    def retryable(self) -> bool:
        """只有限流和暂时性超时可以进入重试分支。"""

        return self.kind in {ErrorKind.RATE_LIMIT, ErrorKind.TIMEOUT}


class UserCancelledError(ModelCallError):
    """用户主动取消请求；不能被当成普通异常再次发起调用。"""

    def __init__(self, message: str = "用户取消了模型调用") -> None:
        super().__init__(ErrorKind.CANCELLED, message)


@dataclass(frozen=True)
class AttemptRecord:
    """一次尝试的可观测记录。"""

    attempt: int
    outcome: str
    error_kind: ErrorKind | None = None
    message: str = ""
    wait_seconds: float = 0.0


@dataclass(frozen=True)
class RetryResult:
    """包装器返回的结构化结果；业务层不应依赖终端打印文本。"""

    status: CallStatus
    value: str | None
    attempts: tuple[AttemptRecord, ...]
    error: ModelCallError | None = None


ModelCall = Callable[[int], str]
WaitFn = Callable[[float, threading.Event | None], bool]


def compute_backoff(
    attempt: int,
    *,
    retry_after: float | None,
    base_delay: float = 0.5,
    max_delay: float = 8.0,
    jitter_ratio: float = 0.1,
    random_fn: Callable[[], float] = random.random,
) -> float:
    """计算下一次尝试前的等待时间，并优先尊重服务端 Retry-After。"""

    if attempt < 1:
        raise ValueError("attempt 必须从 1 开始")
    if base_delay < 0 or max_delay < 0 or base_delay > max_delay:
        raise ValueError("需要满足 0 <= base_delay <= max_delay")
    if not 0 <= jitter_ratio <= 1:
        raise ValueError("jitter_ratio 必须在 0 到 1 之间")

    if retry_after is not None:
        return min(max(0.0, retry_after), max_delay)

    exponential = min(max_delay, base_delay * (2 ** (attempt - 1)))
    jitter = 1 + ((random_fn() * 2) - 1) * jitter_ratio
    return min(max_delay, max(0.0, exponential * jitter))


def wait_with_cancel(
    delay: float,
    cancel_event: threading.Event | None,
) -> bool:
    """等待退避时间；返回 True 表示等待期间收到取消。"""

    if cancel_event is None:
        time.sleep(delay)
        return False
    return cancel_event.wait(delay)


def call_model_with_retry(
    call: ModelCall,
    *,
    max_attempts: int = MAX_ATTEMPTS,
    cancel_event: threading.Event | None = None,
    wait_fn: WaitFn = wait_with_cancel,
    base_delay: float = 0.5,
    max_delay: float = 8.0,
    jitter_ratio: float = 0.1,
) -> RetryResult:
    """最多调用三次模型，并区分可重试、永久失败和用户取消。

    ``wait_fn`` 是可注入的时钟边界：生产环境使用 ``wait_with_cancel``，
    测试或 Demo 可以注入零等待函数，避免测试依赖真实时间。
    """

    if not 1 <= max_attempts <= MAX_ATTEMPTS:
        raise ValueError(f"max_attempts 必须在 1 到 {MAX_ATTEMPTS} 之间")

    records: list[AttemptRecord] = []
    for attempt in range(1, max_attempts + 1):
        if cancel_event is not None and cancel_event.is_set():
            error = UserCancelledError()
            records.append(
                AttemptRecord(attempt, "cancelled_before_attempt", ErrorKind.CANCELLED, str(error))
            )
            return RetryResult(CallStatus.CANCELLED, None, tuple(records), error)

        try:
            value = call(attempt)
        except UserCancelledError as error:
            records.append(
                AttemptRecord(attempt, "cancelled", ErrorKind.CANCELLED, str(error))
            )
            return RetryResult(CallStatus.CANCELLED, None, tuple(records), error)
        except ModelCallError as error:
            if error.kind == ErrorKind.CANCELLED:
                records.append(
                    AttemptRecord(attempt, "cancelled", error.kind, str(error))
                )
                return RetryResult(CallStatus.CANCELLED, None, tuple(records), error)

            if not error.retryable or attempt == max_attempts:
                records.append(
                    AttemptRecord(attempt, "failed", error.kind, str(error))
                )
                return RetryResult(CallStatus.FAILED, None, tuple(records), error)

            delay = compute_backoff(
                attempt,
                retry_after=error.retry_after,
                base_delay=base_delay,
                max_delay=max_delay,
                jitter_ratio=jitter_ratio,
            )
            records.append(
                AttemptRecord(attempt, "retrying", error.kind, str(error), delay)
            )
            if wait_fn(delay, cancel_event):
                cancelled = UserCancelledError()
                records.append(
                    AttemptRecord(
                        attempt,
                        "cancelled_during_backoff",
                        ErrorKind.CANCELLED,
                        str(cancelled),
                    )
                )
                return RetryResult(
                    CallStatus.CANCELLED, None, tuple(records), cancelled
                )
        else:
            records.append(AttemptRecord(attempt, "success"))
            return RetryResult(CallStatus.SUCCEEDED, value, tuple(records))

    raise AssertionError("重试循环应该在返回结果时结束")


class ScriptedModel:
    """按预先写好的脚本返回成功或抛出错误，用于零依赖演示。"""

    def __init__(self, steps: Sequence[str | ModelCallError]) -> None:
        self.steps = tuple(steps)
        self.calls: list[int] = []

    def __call__(self, attempt: int) -> str:
        self.calls.append(attempt)
        if attempt > len(self.steps):
            raise RuntimeError(f"没有为第 {attempt} 次调用提供 mock 行为")
        step = self.steps[attempt - 1]
        if isinstance(step, ModelCallError):
            raise step
        return step


def scenario(name: str) -> tuple[ScriptedModel, WaitFn, threading.Event]:
    """创建一个固定、可重复的 mock 场景。"""

    cancel_event = threading.Event()
    no_wait: WaitFn = lambda _delay, _event: False

    if name == "429-success":
        client = ScriptedModel(
            [
                ModelCallError(
                    ErrorKind.RATE_LIMIT,
                    "请求太频繁，超过服务商速率限制",
                    retry_after=0.2,
                ),
                "第二次调用成功：模型返回了可用结果。",
            ]
        )
        return client, no_wait, cancel_event

    if name == "400":
        client = ScriptedModel(
            [ModelCallError(ErrorKind.BAD_REQUEST, "请求参数无效，缺少 messages")]
        )
        return client, no_wait, cancel_event

    if name == "timeout":
        client = ScriptedModel(
            [
                ModelCallError(ErrorKind.TIMEOUT, "连接超时"),
                ModelCallError(ErrorKind.TIMEOUT, "读取超时"),
                ModelCallError(ErrorKind.TIMEOUT, "总耗时超过预算"),
            ]
        )
        return client, no_wait, cancel_event

    if name == "cancel":
        client = ScriptedModel(
            [
                ModelCallError(
                    ErrorKind.RATE_LIMIT,
                    "请求太频繁，等待 Retry-After 时用户取消",
                    retry_after=0.2,
                ),
                "这次结果不应被调用。",
            ]
        )

        def cancel_during_backoff(
            _delay: float,
            event: threading.Event | None,
        ) -> bool:
            if event is not None:
                event.set()
            return True

        return client, cancel_during_backoff, cancel_event

    raise ValueError(f"未知场景：{name}")


SCENARIOS = ("429-success", "400", "timeout", "cancel")


def run_scenario(name: str) -> RetryResult:
    """运行一个 mock 场景并返回结构化结果。"""

    client, wait_fn, cancel_event = scenario(name)
    return call_model_with_retry(
        client,
        cancel_event=cancel_event,
        wait_fn=wait_fn,
        # Demo 不真的等待，但仍然记录 Retry-After / 指数退避的计算结果。
        jitter_ratio=0.0,
    )


def print_result(name: str, result: RetryResult) -> None:
    """把结构化结果渲染成适合初学者观察的终端输出。"""

    print(f"\n=== {name} ===")
    print(f"最终状态：{result.status.value}")
    if result.value:
        print(f"模型结果：{result.value}")
    if result.error:
        print(f"最终原因：{result.error.kind.value} · {result.error}")
    print("尝试记录：")
    for record in result.attempts:
        kind = record.error_kind.value if record.error_kind else "-"
        wait = f"，等待 {record.wait_seconds:.2f}s" if record.wait_seconds else ""
        print(f"  attempt={record.attempt} outcome={record.outcome} kind={kind}{wait}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="最多三次的模型调用重试与容错 Demo")
    parser.add_argument(
        "--scenario",
        choices=("all", *SCENARIOS),
        default="all",
        help="运行单条路径，或默认依次运行四条路径",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    names = SCENARIOS if args.scenario == "all" else (args.scenario,)
    for name in names:
        print_result(name, run_scenario(name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
