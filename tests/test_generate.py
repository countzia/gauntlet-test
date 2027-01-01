"""Case generation from a real OpenAPI document."""

from __future__ import annotations

from pathlib import Path

from gauntlet.generate import generate_cases
from gauntlet.spec import load_spec


def test_real_openapi_generates_more_than_zero_cases(fixture_spec: Path) -> None:
    spec = load_spec(fixture_spec)
    cases = generate_cases(spec)
    assert len(cases) > 0
    assert any(case.kind == "happy" for case in cases)
    assert any(case.kind == "negative" for case in cases)


def test_happy_path_uses_examples_and_documented_success_status(fixture_spec: Path) -> None:
    spec = load_spec(fixture_spec)
    cases = generate_cases(spec)
    create = next(case for case in cases if case.case_id == "createWidget::happy")
    assert create.expected_statuses == (201,)
    assert create.body["name"]
    assert create.body["quantity"] >= 1
    assert create.body["sku"] in {"alpha", "beta"}
    assert "@" in create.body["contact"]

    get_widget = next(case for case in cases if case.case_id == "getWidget::happy")
    assert get_widget.path_params["widget_id"] == 7
    assert get_widget.expected_statuses == (200,)


def test_negative_cases_expect_documented_validation_status_not_any_4xx(
    fixture_spec: Path,
) -> None:
    spec = load_spec(fixture_spec)
    cases = generate_cases(spec)
    missing = next(case for case in cases if case.case_id == "createWidget::missing-body-name")
    # The spec documents both 422 and 401. A missing field must expect 422 only.
    assert missing.expected_statuses == (422,)
    assert 401 not in missing.expected_statuses
    assert 400 not in missing.expected_statuses


def test_schema_constraints_produce_boundary_and_negative_cases(fixture_spec: Path) -> None:
    spec = load_spec(fixture_spec)
    ids = {case.case_id for case in generate_cases(spec)}
    assert "createWidget::minLength-body-name" in ids
    assert "createWidget::maxLength-body-name" in ids
    assert "createWidget::below-minimum-body-quantity" in ids
    assert "createWidget::above-maximum-body-quantity" in ids
    assert "createWidget::enum-body-sku" in ids
    assert "createWidget::format-body-contact" in ids
    assert "createWidget::type-body-quantity" in ids
    assert "getWidget::below-minimum-path-widget_id" in ids


def test_valid_numeric_edges_are_generated_for_get(fixture_spec: Path) -> None:
    spec = load_spec(fixture_spec)
    cases = generate_cases(spec)
    minimum = next(
        case for case in cases if case.case_id == "getWidget::valid-path-widget_id-minimum"
    )
    assert minimum.path_params["widget_id"] == 1
    assert minimum.expected_statuses == (200,)
    assert minimum.expect_success is True


def test_skip_negative_keeps_happy_and_valid_boundaries(fixture_spec: Path) -> None:
    spec = load_spec(fixture_spec)
    cases = generate_cases(spec, include_negative=False)
    assert cases
    assert all(case.kind != "negative" for case in cases)
