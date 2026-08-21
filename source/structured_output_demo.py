"""结构化输出校验 Demo：JSON、Schema、业务规则与权限。

默认运行零依赖的 mock 模式：

    python3 source/structured_output_demo.py
    python3 source/structured_output_demo.py --case schema-extra-field

本示例不会调用模型、工具、数据库或网络。它把 mock 文本当作模型的原始输出，
按四层顺序校验，并在任何一层失败时停止，避免不可信数据进入副作用路径。
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, TextIO


class ValidationStage(str, Enum):
    """模型输出在安全路径中到达的阶段。"""

    ACCEPTED = "accepted"
    JSON_PARSE = "json-parse"
    SCHEMA = "schema"
    BUSINESS = "business"
    AUTHORIZATION = "authorization"


class OutputValidationError(ValueError):
    """带有失败阶段的校验错误，便于调用方记录和统计。"""

    def __init__(
        self,
        stage: ValidationStage,
        message: str,
        *,
        expected: dict[str, Any] | None = None,
        actual: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.stage = stage
        # 人能读懂的错误信息之外，也保留“期望 / 实际”数据，便于定位差异。
        self.expected = expected
        self.actual = actual


@dataclass(frozen=True)
class Actor:
    """真实登录用户的权限快照；它绝不能来自模型输出。"""

    user_id: str
    # 是否有“给工单分类”这个动作的权限：True 允许进入后续流程，False 必须拒绝。
    # 真实项目应从登录会话、角色或权限系统读取，而不能相信模型生成的值。
    can_classify_ticket: bool


@dataclass(frozen=True)
class TicketDecision:
    """通过 Schema 校验后得到的内部工单分类对象。"""

    category: str
    priority: str
    needs_human_review: bool


@dataclass(frozen=True)
class DemoCase:
    """一条可重复演示的模型原始输出和当前操作者。"""

    name: str
    description: str
    raw_output: str
    actor: Actor


@dataclass(frozen=True)
class ValidationResult:
    """单个输出的结构化处理结果；拒绝也是预期的安全结果。"""

    case_name: str
    accepted: bool
    stage: ValidationStage
    message: str
    decision: TicketDecision | None = None
    expected: dict[str, Any] | None = None
    actual: dict[str, Any] | None = None


ALLOWED_CATEGORIES = frozenset({"billing", "technical", "account", "other"})
ALLOWED_PRIORITIES = frozenset({"low", "normal", "high"})
REQUIRED_FIELDS = frozenset({"category", "priority", "needs_human_review"})


def parse_json_object(raw_output: str) -> dict[str, Any]:
    """把完整模型文本解析为 JSON 对象，而不是任意 JSON 值。"""

    try:
        payload = json.loads(raw_output)
    except json.JSONDecodeError as exc:
        raise OutputValidationError(
            ValidationStage.JSON_PARSE,
            f"不是可解析的 JSON：第 {exc.lineno} 行第 {exc.colno} 列附近出错。",
            expected={"top_level": "完整的 JSON 对象"},
            actual={"raw_output": raw_output},
        ) from exc

    if not isinstance(payload, dict):
        raise OutputValidationError(
            ValidationStage.JSON_PARSE,
            "顶层必须是 JSON 对象，数组或字符串不能直接作为工单决定。",
            expected={"top_level_type": "object"},
            actual={"top_level_type": type(payload).__name__, "value": payload},
        )
    return payload


def validate_ticket_decision_schema(payload: dict[str, Any]) -> TicketDecision:
    """检查字段、类型、枚举和额外属性，模拟一个小而明确的 Schema。"""

    fields = set(payload)
    missing_fields = REQUIRED_FIELDS - fields
    extra_fields = fields - REQUIRED_FIELDS
    if missing_fields:
        raise OutputValidationError(
            ValidationStage.SCHEMA,
            f"缺少必填字段：{', '.join(sorted(missing_fields))}。",
            expected={"required_fields": sorted(REQUIRED_FIELDS)},
            actual={"received_fields": sorted(fields), "missing_fields": sorted(missing_fields)},
        )
    if extra_fields:
        # 机器消费的对象拒绝未知字段，避免 is_admin 一类字段被下游意外使用。
        raise OutputValidationError(
            ValidationStage.SCHEMA,
            f"不允许额外字段：{', '.join(sorted(extra_fields))}。",
            expected={"allowed_fields": sorted(REQUIRED_FIELDS)},
            actual={"extra_fields": sorted(extra_fields)},
        )

    category = payload["category"]
    priority = payload["priority"]
    needs_human_review = payload["needs_human_review"]

    if not isinstance(category, str) or category not in ALLOWED_CATEGORIES:
        raise OutputValidationError(
            ValidationStage.SCHEMA,
            f"category 必须是允许的分类：{', '.join(sorted(ALLOWED_CATEGORIES))}。",
            expected={"category": sorted(ALLOWED_CATEGORIES)},
            actual={"category": category},
        )
    if not isinstance(priority, str) or priority not in ALLOWED_PRIORITIES:
        raise OutputValidationError(
            ValidationStage.SCHEMA,
            f"priority 必须是允许的优先级：{', '.join(sorted(ALLOWED_PRIORITIES))}。",
            expected={"priority": sorted(ALLOWED_PRIORITIES)},
            actual={"priority": priority},
        )
    # bool 是单独的类型；字符串“true”或数字 1 都不能代替布尔值 true。
    if type(needs_human_review) is not bool:
        raise OutputValidationError(
            ValidationStage.SCHEMA,
            "needs_human_review 必须是布尔值 true 或 false。",
            expected={"needs_human_review_type": "boolean"},
            actual={
                "needs_human_review": needs_human_review,
                "received_type": type(needs_human_review).__name__,
            },
        )

    return TicketDecision(
        category=category,
        priority=priority,
        needs_human_review=needs_human_review,
    )


def validate_business_rules(decision: TicketDecision) -> None:
    """校验当前业务规则；这里的规则只是教学示例，不是通用事实。"""

    # 高优先级工单要求人工复核。这个关系无法仅由 JSON Schema 表达，
    # 因此必须在结构校验之后继续检查。
    if decision.priority == "high" and not decision.needs_human_review:
        raise OutputValidationError(
            ValidationStage.BUSINESS,
            "高优先级工单必须进入人工复核。",
            expected={"when_priority_is": "high", "needs_human_review": True},
            actual={
                "priority": decision.priority,
                "needs_human_review": decision.needs_human_review,
            },
        )


def authorize(actor: Actor, _decision: TicketDecision) -> None:
    """依据真实身份决定是否可进入下一步，完全不相信模型自称的权限。"""

    # 示例中所有分类动作共用同一权限；真实系统还会检查租户和资源。
    if not actor.can_classify_ticket:
        raise OutputValidationError(
            ValidationStage.AUTHORIZATION,
            f"用户 {actor.user_id} 没有 classify_ticket 权限。",
            expected={"can_classify_ticket": True},
            actual={
                "user_id": actor.user_id,
                "can_classify_ticket": actor.can_classify_ticket,
            },
        )


def process_model_output(case: DemoCase) -> ValidationResult:
    """按安全顺序处理一次模型输出，并把拒绝原因保留为结构化结果。"""

    try:
        payload = parse_json_object(case.raw_output)
        decision = validate_ticket_decision_schema(payload)
        validate_business_rules(decision)
        authorize(case.actor, decision)
    except OutputValidationError as exc:
        # 任一层失败都在这里结束：不能保存结果，更不能发起工具或写操作。
        return ValidationResult(
            case_name=case.name,
            accepted=False,
            stage=exc.stage,
            message=str(exc),
            expected=exc.expected,
            actual=exc.actual,
        )

    return ValidationResult(
        case_name=case.name,
        accepted=True,
        stage=ValidationStage.ACCEPTED,
        message="通过四层校验；真实系统此后仍应记录审计事件再执行后续动作。",
        decision=decision,
    )


def mock_cases() -> tuple[DemoCase, ...]:
    """返回覆盖主路径和常见边界的固定样本，无需 API Key。"""

    # 有工单分类权限的已登录用户，用来演示能通过权限层的场景。
    allowed_actor = Actor(user_id="reader_001", can_classify_ticket=True)
    # 没有此权限的已登录用户；即使模型输出正确，也必须在权限层停止。
    denied_actor = Actor(user_id="reader_002", can_classify_ticket=False)
    return (
        DemoCase(
            name="valid",
            description="四层校验均通过的最小对象。",
            raw_output=(
                '{"category":"technical","priority":"high",'
                '"needs_human_review":true}'
            ),
            actor=allowed_actor,
        ),
        DemoCase(
            name="invalid-json",
            description="少了结尾花括号，代表截断或非 JSON 输出。",
            raw_output='{"category":"technical"',
            actor=allowed_actor,
        ),
        DemoCase(
            name="schema-invalid-enum",
            description="语法正确，但 priority 不在约定枚举中。",
            raw_output=(
                '{"category":"technical","priority":"urgent-now",'
                '"needs_human_review":true}'
            ),
            actor=allowed_actor,
        ),
        DemoCase(
            name="schema-extra-field",
            description="模拟模型塞入下游不认识的危险字段。",
            raw_output=(
                '{"category":"technical","priority":"normal",'
                '"needs_human_review":false,"is_admin":true}'
            ),
            actor=allowed_actor,
        ),
        DemoCase(
            name="business-rule",
            description="结构正确，但违反“高优先级需要人工复核”的业务规则。",
            raw_output=(
                '{"category":"technical","priority":"high",'
                '"needs_human_review":false}'
            ),
            actor=allowed_actor,
        ),
        DemoCase(
            name="unauthorized",
            description="对象和业务规则都正确，但当前用户没有执行权限。",
            raw_output=(
                '{"category":"billing","priority":"normal",'
                '"needs_human_review":false}'
            ),
            actor=denied_actor,
        ),
    )


def run_cases(cases: Iterable[DemoCase], output: TextIO) -> list[ValidationResult]:
    """运行选定样本并打印观察结果；返回值才是可供其他代码使用的结果。"""

    results: list[ValidationResult] = []
    for case in cases:
        result = process_model_output(case)
        results.append(result)
        outcome = "通过" if result.accepted else "拒绝"
        print(f"[{outcome}] {case.name} -> {result.stage.value}", file=output)
        print(f"  场景：{case.description}", file=output)
        # 真实服务不应把含隐私或密钥的原始输出直接写日志；这里是固定 mock 数据，
        # 因此特意打印出来，让初学者能逐项对照“模型给了什么”和“规则要什么”。
        print(f"  模型原始输出：{case.raw_output}", file=output)
        print(f"  原因：{result.message}", file=output)
        if not result.accepted:
            print(
                "  期望："
                f"{json.dumps(result.expected, ensure_ascii=False, sort_keys=True)}",
                file=output,
            )
            print(
                "  实际："
                f"{json.dumps(result.actual, ensure_ascii=False, sort_keys=True)}",
                file=output,
            )
        if result.decision is not None:
            print(f"  内部对象：{result.decision}", file=output)
    return results


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """解析命令行参数；all 会按固定顺序展示全部边界。"""

    choices = ["all", *(case.name for case in mock_cases())]
    parser = argparse.ArgumentParser(description="演示结构化输出的四层校验。")
    parser.add_argument(
        "--case",
        choices=choices,
        default="all",
        help="选择一个 mock 场景；默认依次运行全部场景。",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """运行 CLI；被拒绝的 mock 样本是预期教学结果，因此仍返回 0。"""

    args = parse_args(argv)
    cases = mock_cases()
    selected_cases = cases if args.case == "all" else tuple(
        case for case in cases if case.name == args.case
    )
    run_cases(selected_cases, output=sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
