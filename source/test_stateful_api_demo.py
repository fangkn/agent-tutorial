"""stateful_api_demo 的零依赖单元测试。"""

from __future__ import annotations

import io
import unittest

try:
    from source.stateful_api_demo import (
        run_client_history_example,
        run_previous_response_id_example,
        render_previous_response_id_example,
    )
except ModuleNotFoundError:
    from stateful_api_demo import (
        run_client_history_example,
        run_previous_response_id_example,
        render_previous_response_id_example,
    )


class StatefulApiDemoTest(unittest.TestCase):
    def test_client_managed_history_resends_prior_items(self) -> None:
        conversation, provider = run_client_history_example()

        self.assertEqual([request.input_item_count for request in provider.requests], [1, 3])
        self.assertEqual(
            [request.previous_response_id for request in provider.requests],
            [None, None],
        )
        self.assertEqual(len(conversation.history), 4)

    def test_previous_response_id_sends_only_the_new_item(self) -> None:
        conversation, provider, results = run_previous_response_id_example(
            simulate_loss=False
        )

        self.assertEqual([request.input_item_count for request in provider.requests], [1, 1])
        self.assertIsNone(provider.requests[0].previous_response_id)
        self.assertEqual(provider.requests[1].previous_response_id, "resp_1")
        self.assertEqual(provider.requests[1].resolved_context_count, 3)
        self.assertFalse(any(result.used_local_recovery for result in results))
        self.assertEqual(conversation.last_response_id, "resp_2")

    def test_missing_response_id_recovers_from_local_history(self) -> None:
        conversation, provider, results = run_previous_response_id_example(
            simulate_loss=True
        )

        self.assertEqual(conversation.recovery_count, 1)
        self.assertTrue(results[-1].used_local_recovery)
        self.assertIsNone(provider.requests[-1].previous_response_id)
        self.assertEqual(provider.requests[-1].input_item_count, 5)
        self.assertEqual(conversation.last_response_id, "resp_3")

    def test_rendered_output_explains_recovery(self) -> None:
        output = io.StringIO()

        render_previous_response_id_example(output, simulate_loss=True)

        self.assertIn("应用发送项目数：1", output.getvalue())
        self.assertIn("本地恢复次数：1", output.getvalue())
        self.assertIn("旧 ID 已失效", output.getvalue())


if __name__ == "__main__":
    unittest.main()
