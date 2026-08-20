"""retry_tolerance_demo 的零依赖单元测试。"""

from __future__ import annotations

import threading
import unittest

try:
    from source.retry_tolerance_demo import (
        CallStatus,
        ErrorKind,
        ModelCallError,
        call_model_with_retry,
        run_scenario,
    )
except ModuleNotFoundError:
    from retry_tolerance_demo import (  # type: ignore[no-redef]
        CallStatus,
        ErrorKind,
        ModelCallError,
        call_model_with_retry,
        run_scenario,
    )


class RetryToleranceDemoTest(unittest.TestCase):
    def test_429_respects_retry_after_and_succeeds_on_second_attempt(self) -> None:
        result = run_scenario("429-success")

        self.assertEqual(result.status, CallStatus.SUCCEEDED)
        self.assertEqual(len(result.attempts), 2)
        self.assertEqual(result.attempts[0].error_kind, ErrorKind.RATE_LIMIT)
        self.assertEqual(result.attempts[0].wait_seconds, 0.2)
        self.assertEqual(result.attempts[-1].outcome, "success")

    def test_400_is_permanent_and_is_not_retried(self) -> None:
        result = run_scenario("400")

        self.assertEqual(result.status, CallStatus.FAILED)
        self.assertEqual(len(result.attempts), 1)
        self.assertEqual(result.error.kind, ErrorKind.BAD_REQUEST)  # type: ignore[union-attr]

    def test_persistent_timeout_stops_at_three_attempts(self) -> None:
        result = run_scenario("timeout")

        self.assertEqual(result.status, CallStatus.FAILED)
        self.assertEqual(len(result.attempts), 3)
        self.assertTrue(all(item.error_kind == ErrorKind.TIMEOUT for item in result.attempts))
        self.assertEqual(result.attempts[-1].outcome, "failed")

    def test_user_cancel_during_backoff_stops_before_next_model_call(self) -> None:
        result = run_scenario("cancel")

        self.assertEqual(result.status, CallStatus.CANCELLED)
        self.assertEqual(len(result.attempts), 2)
        self.assertEqual(result.attempts[0].error_kind, ErrorKind.RATE_LIMIT)
        self.assertEqual(result.attempts[-1].outcome, "cancelled_during_backoff")

    def test_cancelled_event_is_checked_before_attempt(self) -> None:
        event = threading.Event()
        event.set()
        calls: list[int] = []

        def call(attempt: int) -> str:
            calls.append(attempt)
            return "不应执行"

        result = call_model_with_retry(call, cancel_event=event, wait_fn=lambda _d, _e: False)

        self.assertEqual(result.status, CallStatus.CANCELLED)
        self.assertEqual(calls, [])

    def test_max_attempts_cannot_exceed_three(self) -> None:
        with self.assertRaises(ValueError):
            call_model_with_retry(
                lambda _attempt: "ok",
                max_attempts=4,
                wait_fn=lambda _d, _e: False,
            )

    def test_bad_request_error_is_not_marked_retryable(self) -> None:
        error = ModelCallError(ErrorKind.BAD_REQUEST, "参数不完整")

        self.assertFalse(error.retryable)


if __name__ == "__main__":
    unittest.main()
