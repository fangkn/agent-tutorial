"""structured_output_demo 的零依赖单元测试。"""

from __future__ import annotations

import io
import unittest

try:
    from source.structured_output_demo import (
        ValidationStage,
        DemoCase,
        mock_cases,
        process_model_output,
        run_cases,
    )
except ModuleNotFoundError:
    from structured_output_demo import (
        ValidationStage,
        DemoCase,
        mock_cases,
        process_model_output,
        run_cases,
    )


class StructuredOutputDemoTest(unittest.TestCase):
    def case(self, name: str) -> DemoCase:
        return next(case for case in mock_cases() if case.name == name)

    def test_valid_output_passes_all_four_layers(self) -> None:
        result = process_model_output(self.case("valid"))

        self.assertTrue(result.accepted)
        self.assertEqual(result.stage, ValidationStage.ACCEPTED)
        self.assertEqual(result.decision.category, "technical")

    def test_invalid_json_stops_before_schema_validation(self) -> None:
        result = process_model_output(self.case("invalid-json"))

        self.assertFalse(result.accepted)
        self.assertEqual(result.stage, ValidationStage.JSON_PARSE)

    def test_extra_field_is_rejected_by_schema(self) -> None:
        result = process_model_output(self.case("schema-extra-field"))

        self.assertFalse(result.accepted)
        self.assertEqual(result.stage, ValidationStage.SCHEMA)
        self.assertIn("is_admin", result.message)
        self.assertEqual(result.expected["allowed_fields"], [
            "category",
            "needs_human_review",
            "priority",
        ])
        self.assertEqual(result.actual["extra_fields"], ["is_admin"])

    def test_business_and_permission_failures_are_distinct(self) -> None:
        business_result = process_model_output(self.case("business-rule"))
        authorization_result = process_model_output(self.case("unauthorized"))

        self.assertEqual(business_result.stage, ValidationStage.BUSINESS)
        self.assertEqual(authorization_result.stage, ValidationStage.AUTHORIZATION)

    def test_run_cases_returns_results_and_prints_observations(self) -> None:
        output = io.StringIO()

        results = run_cases((self.case("valid"), self.case("invalid-json")), output)

        self.assertEqual([result.accepted for result in results], [True, False])
        self.assertIn("[通过] valid", output.getvalue())
        self.assertIn("[拒绝] invalid-json", output.getvalue())
        self.assertIn("模型原始输出", output.getvalue())
        self.assertIn("期望：", output.getvalue())
        self.assertIn("实际：", output.getvalue())


if __name__ == "__main__":
    unittest.main()
