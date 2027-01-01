"""Response checks must flag real drift and leave conforming payloads alone."""

from __future__ import annotations

import json
from pathlib import Path

from gauntlet.generate import generate_cases
from gauntlet.spec import load_spec
from gauntlet.validate import evaluate_response


def _operation(spec_path: Path, operation_id: str):
    spec = load_spec(spec_path)
    operation = next(op for op in spec.operations if op.operation_id == operation_id)
    case = next(
        item
        for item in generate_cases(spec)
        if item.operation_id == operation_id and item.kind == "happy"
    )
    return operation, case


def test_conforming_success_body_is_not_flagged(fixture_spec: Path) -> None:
    operation, case = _operation(fixture_spec, "createWidget")
    body = {"id": 1, "name": "Anvil", "quantity": 2, "sku": "alpha"}
    failures, parsed = evaluate_response(
        operation,
        case,
        201,
        {"content-type": "application/json"},
        json.dumps(body),
    )
    assert failures == []
    assert parsed == body


def test_missing_required_response_field_is_flagged(fixture_spec: Path) -> None:
    operation, case = _operation(fixture_spec, "createWidget")
    body = {"id": 1, "name": "Anvil", "quantity": 2}
    failures, _ = evaluate_response(
        operation,
        case,
        201,
        {"content-type": "application/json"},
        json.dumps(body),
    )
    assert failures
    assert any("sku" in message for message in failures)


def test_wrong_response_type_is_flagged(fixture_spec: Path) -> None:
    operation, case = _operation(fixture_spec, "createWidget")
    body = {"id": 1, "name": "Anvil", "quantity": "two", "sku": "alpha"}
    failures, _ = evaluate_response(
        operation,
        case,
        201,
        {"content-type": "application/json"},
        json.dumps(body),
    )
    assert any("quantity" in message for message in failures)


def test_additional_property_is_flagged_when_schema_forbids_it(fixture_spec: Path) -> None:
    operation, case = _operation(fixture_spec, "createWidget")
    body = {"id": 1, "name": "Anvil", "quantity": 2, "sku": "alpha", "debug": True}
    failures, _ = evaluate_response(
        operation,
        case,
        201,
        {"content-type": "application/json"},
        json.dumps(body),
    )
    assert any("debug" in message or "Additional properties" in message for message in failures)


def test_extra_field_is_allowed_when_schema_does_not_forbid_it(tmp_path: Path) -> None:
    spec_path = tmp_path / "open.yaml"
    spec_path.write_text(
        """
openapi: 3.0.3
info: {title: Open, version: "1"}
paths:
  /ping:
    get:
      operationId: ping
      responses:
        "200":
          description: ok
          content:
            application/json:
              schema:
                type: object
                required: [ok]
                properties:
                  ok: {type: boolean}
""",
        encoding="utf-8",
    )
    operation, case = _operation(spec_path, "ping")
    failures, _ = evaluate_response(
        operation,
        case,
        200,
        {"content-type": "application/json"},
        json.dumps({"ok": True, "trace_id": "abc"}),
    )
    assert failures == []


def test_negative_case_does_not_accept_a_different_4xx(fixture_spec: Path) -> None:
    spec = load_spec(fixture_spec)
    operation = next(op for op in spec.operations if op.operation_id == "createWidget")
    case = next(
        item for item in generate_cases(spec) if item.case_id == "createWidget::missing-body-name"
    )
    failures, _ = evaluate_response(
        operation,
        case,
        401,
        {"content-type": "application/json"},
        json.dumps({"error": "unauthorized", "message": "login required"}),
    )
    assert failures
    assert any("expected status 422" in message for message in failures)


def test_negative_case_accepts_the_documented_validation_status(fixture_spec: Path) -> None:
    spec = load_spec(fixture_spec)
    operation = next(op for op in spec.operations if op.operation_id == "createWidget")
    case = next(
        item for item in generate_cases(spec) if item.case_id == "createWidget::missing-body-name"
    )
    failures, _ = evaluate_response(
        operation,
        case,
        422,
        {"content-type": "application/json"},
        json.dumps({"error": "validation_error", "message": "name is required"}),
    )
    assert failures == []


def test_undocumented_success_status_is_flagged(fixture_spec: Path) -> None:
    operation, case = _operation(fixture_spec, "createWidget")
    failures, _ = evaluate_response(
        operation,
        case,
        200,
        {"content-type": "application/json"},
        json.dumps({"id": 1, "name": "Anvil", "quantity": 2, "sku": "alpha"}),
    )
    assert any("expected status 201" in message for message in failures)
