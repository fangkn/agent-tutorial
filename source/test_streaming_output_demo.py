"""streaming_output_demo 的零依赖单元测试。"""

from __future__ import annotations

import io
import unittest

try:
    from source.streaming_output_demo import StreamStatus, mock_events, run_stream
except ModuleNotFoundError:
    from streaming_output_demo import StreamStatus, mock_events, run_stream


class StreamingOutputDemoTest(unittest.TestCase):
    def test_mock_stream_accumulates_text_and_tool_arguments(self) -> None:
        output = io.StringIO()

        result = run_stream(mock_events(), delay=0, output=output)

        self.assertEqual(result.status, StreamStatus.COMPLETED)
        self.assertIn("不能把每个片段都当成完整答案", result.text())
        self.assertEqual(
            result.parsed_tool_arguments()["call_weather_1"],
            {"city": "北京", "unit": "celsius"},
        )
        self.assertEqual(result.duplicate_completions, 1)

    def test_cancel_stops_before_requested_event(self) -> None:
        output = io.StringIO()

        result = run_stream(mock_events(), delay=0, cancel_after=5, output=output)

        self.assertEqual(result.status, StreamStatus.CANCELLED)
        self.assertIn("应该同时关闭上游连接", output.getvalue())
        self.assertEqual(result.tool_argument_parts, {})


if __name__ == "__main__":
    unittest.main()
