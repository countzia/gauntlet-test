"""Generate a finite, deterministic contract-test matrix from an OpenAPI spec."""

from __future__ import annotations

import copy
from typing import Any

from gauntlet.models import ApiSpec, CaseKind, ContractCase, Operation, Parameter
from gauntlet.schema import (
    first_concrete_schema,
    generate_valid_value,
    invalid_format_value,
    primary_type,
)
from gauntlet.spec import (
    json_media,
    preferred_validation_statuses,
    success_status_codes,
)

SKIP_FORMATS = {"binary", "password"}


def generate_cases(spec: ApiSpec, include_negative: bool = True) -> list[ContractCase]:
    cases: list[ContractCase] = []
    for operation in spec.operations:
        cases.extend(_cases_for_operation(operation, include_negative=include_negative))
    return cases


def _cases_for_operation(operation: Operation, include_negative: bool) -> list[ContractCase]:
    baseline = _baseline_request(operation)
    success = tuple(success_status_codes(operation))
    cases = [
        ContractCase(
            case_id=f"{operation.operation_id}::happy",
            operation_id=operation.operation_id,
            method=operation.method,
            path_template=operation.path,
            kind="happy",
            title=f"Happy path {operation.method} {operation.path}",
            path_params=copy.deepcopy(baseline["path_params"]),
            query=copy.deepcopy(baseline["query"]),
            headers=copy.deepcopy(baseline["headers"]),
            body=copy.deepcopy(baseline["body"]),
            content_type=baseline["content_type"],
            expected_statuses=success if success else (200,),
            expect_success=True,
        )
    ]

    if operation.method in {"GET", "HEAD"}:
        cases.extend(_valid_boundary_cases(operation, baseline, success))

    if include_negative:
        cases.extend(_negative_cases(operation, baseline))
    return cases


def _baseline_request(operation: Operation) -> dict[str, Any]:
    path_params: dict[str, Any] = {}
    query: dict[str, Any] = {}
    headers: dict[str, str] = {}

    for param in operation.parameters:
        value = generate_valid_value(param.schema, example=param.example)
        if param.location == "path":
            path_params[param.name] = value
        elif param.location == "query" and (param.required or param.example is not None):
            query[param.name] = value
        elif param.location == "header" and param.required:
            headers[param.name] = str(value)

    body = None
    content_type = None
    if operation.request_body is not None:
        media = json_media(operation.request_body.content)
        if media is not None:
            content_type = media.content_type
            schema = media.schema or {}
            body = generate_valid_value(schema, example=media.example)

    return {
        "path_params": path_params,
        "query": query,
        "headers": headers,
        "body": body,
        "content_type": content_type,
    }


def _valid_boundary_cases(
    operation: Operation, baseline: dict[str, Any], success: tuple[int, ...]
) -> list[ContractCase]:
    """Happy-path neighbours: values that sit on the documented min/max edges."""
    cases: list[ContractCase] = []
    expected = success if success else (200,)
    for param in operation.parameters:
        if param.location not in {"query", "path"}:
            continue
        schema = first_concrete_schema(param.schema)
        for label, value in _valid_numeric_edges(schema):
            mutated = copy.deepcopy(baseline)
            if param.location == "path":
                mutated["path_params"][param.name] = value
            else:
                mutated["query"][param.name] = value
            cases.append(
                _case(
                    operation,
                    mutated,
                    kind="boundary",
                    suffix=f"valid-{param.location}-{param.name}-{label}",
                    title=(f"Valid boundary {param.location} '{param.name}' = {value!r} ({label})"),
                    expected=expected,
                    expect_success=True,
                    mutation=f"{param.name}={value!r}",
                )
            )
    return cases


def _negative_cases(operation: Operation, baseline: dict[str, Any]) -> list[ContractCase]:
    cases: list[ContractCase] = []
    expected = preferred_validation_statuses(operation)

    body_schema = _body_schema(operation)
    if isinstance(baseline["body"], dict) and body_schema:
        cases.extend(_negative_object_fields(operation, baseline, body_schema, expected, "body"))

    for param in operation.parameters:
        if param.location == "path":
            cases.extend(_negative_parameter(operation, baseline, param, expected))
        elif param.location == "query":
            if param.required:
                mutated = copy.deepcopy(baseline)
                mutated["query"].pop(param.name, None)
                cases.append(
                    _negative_case(
                        operation,
                        mutated,
                        expected,
                        suffix=f"missing-query-{param.name}",
                        title=f"Missing required query parameter '{param.name}'",
                        mutation=f"omit query.{param.name}",
                    )
                )
            cases.extend(_negative_parameter(operation, baseline, param, expected))
    return cases


def _body_schema(operation: Operation) -> dict[str, Any] | None:
    if operation.request_body is None:
        return None
    media = json_media(operation.request_body.content)
    if media is None or media.schema is None:
        return None
    return first_concrete_schema(media.schema)


def _negative_object_fields(
    operation: Operation,
    baseline: dict[str, Any],
    schema: dict[str, Any],
    expected: tuple[int, ...],
    location: str,
) -> list[ContractCase]:
    cases: list[ContractCase] = []
    properties = schema.get("properties") or {}
    required = list(schema.get("required") or [])

    for name in required:
        mutated = copy.deepcopy(baseline)
        if isinstance(mutated["body"], dict):
            mutated["body"].pop(name, None)
        cases.append(
            _negative_case(
                operation,
                mutated,
                expected,
                suffix=f"missing-{location}-{name}",
                title=f"Missing required {location} field '{name}'",
                mutation=f"omit {location}.{name}",
            )
        )

    for name, prop in properties.items():
        if not isinstance(prop, dict):
            continue
        cases.extend(
            _constraint_mutations(
                operation,
                baseline,
                expected,
                location=location,
                name=name,
                schema=prop,
                apply=lambda mutated, field, value: _set_body_field(mutated, field, value),
            )
        )
    return cases


def _negative_parameter(
    operation: Operation,
    baseline: dict[str, Any],
    param: Parameter,
    expected: tuple[int, ...],
) -> list[ContractCase]:
    def apply(mutated: dict[str, Any], field: str, value: Any) -> None:
        if param.location == "path":
            mutated["path_params"][field] = value
        elif param.location == "query":
            mutated["query"][field] = value

    # Ensure the parameter is present before mutating it.
    seeded = copy.deepcopy(baseline)
    if param.location == "query" and param.name not in seeded["query"]:
        seeded["query"][param.name] = generate_valid_value(param.schema, example=param.example)

    return _constraint_mutations(
        operation,
        seeded,
        expected,
        location=param.location,
        name=param.name,
        schema=param.schema,
        apply=apply,
    )


def _constraint_mutations(
    operation: Operation,
    baseline: dict[str, Any],
    expected: tuple[int, ...],
    location: str,
    name: str,
    schema: dict[str, Any],
    apply: Any,
) -> list[ContractCase]:
    cases: list[ContractCase] = []
    schema = first_concrete_schema(schema)
    schema_type = primary_type(schema)

    type_mismatch = _type_mismatch_value(schema_type)
    if type_mismatch is not None:
        mutated = copy.deepcopy(baseline)
        apply(mutated, name, type_mismatch)
        cases.append(
            _negative_case(
                operation,
                mutated,
                expected,
                suffix=f"type-{location}-{name}",
                title=f"Type mismatch for {location} '{name}'",
                mutation=f"{location}.{name}={type_mismatch!r}",
            )
        )

    enum = schema.get("enum")
    if isinstance(enum, list) and enum:
        invalid = _value_not_in_enum(enum)
        mutated = copy.deepcopy(baseline)
        apply(mutated, name, invalid)
        cases.append(
            _negative_case(
                operation,
                mutated,
                expected,
                suffix=f"enum-{location}-{name}",
                title=f"Value outside enum for {location} '{name}'",
                mutation=f"{location}.{name}={invalid!r}",
            )
        )

    fmt = schema.get("format")
    if isinstance(fmt, str) and fmt not in SKIP_FORMATS and schema_type == "string":
        invalid = invalid_format_value(fmt)
        mutated = copy.deepcopy(baseline)
        apply(mutated, name, invalid)
        cases.append(
            _negative_case(
                operation,
                mutated,
                expected,
                suffix=f"format-{location}-{name}",
                title=f"Invalid format '{fmt}' for {location} '{name}'",
                mutation=f"{location}.{name}={invalid!r}",
            )
        )

    min_length = schema.get("minLength")
    if isinstance(min_length, int) and min_length > 0:
        invalid = "x" * (min_length - 1)
        mutated = copy.deepcopy(baseline)
        apply(mutated, name, invalid)
        cases.append(
            _negative_case(
                operation,
                mutated,
                expected,
                suffix=f"minLength-{location}-{name}",
                title=f"{location} '{name}' shorter than minLength {min_length}",
                mutation=f"{location}.{name} length {min_length - 1}",
            )
        )

    max_length = schema.get("maxLength")
    if isinstance(max_length, int):
        invalid = "x" * (max_length + 1)
        mutated = copy.deepcopy(baseline)
        apply(mutated, name, invalid)
        cases.append(
            _negative_case(
                operation,
                mutated,
                expected,
                suffix=f"maxLength-{location}-{name}",
                title=f"{location} '{name}' longer than maxLength {max_length}",
                mutation=f"{location}.{name} length {max_length + 1}",
            )
        )

    for label, value in _invalid_numeric_edges(schema):
        mutated = copy.deepcopy(baseline)
        apply(mutated, name, value)
        cases.append(
            _negative_case(
                operation,
                mutated,
                expected,
                suffix=f"{label}-{location}-{name}",
                title=f"{location} '{name}' {label.replace('-', ' ')} ({value!r})",
                mutation=f"{location}.{name}={value!r}",
            )
        )
    return cases


def _set_body_field(mutated: dict[str, Any], field: str, value: Any) -> None:
    if not isinstance(mutated["body"], dict):
        mutated["body"] = {}
    mutated["body"][field] = value


def _type_mismatch_value(schema_type: str | None) -> Any | None:
    if schema_type in {"integer", "number"}:
        return "not-a-number"
    if schema_type == "boolean":
        return "not-a-boolean"
    if schema_type == "string":
        return 12345
    if schema_type == "array":
        return {"not": "an-array"}
    if schema_type == "object":
        return ["not-an-object"]
    return None


def _value_not_in_enum(enum: list[Any]) -> Any:
    candidate = "__gauntlet_not_in_enum__"
    if candidate not in enum:
        return candidate
    return {"unexpected": True}


def _valid_numeric_edges(schema: dict[str, Any]) -> list[tuple[str, int | float]]:
    schema_type = primary_type(schema)
    if schema_type not in {"integer", "number"}:
        return []
    edges: list[tuple[str, int | float]] = []
    minimum = schema.get("minimum")
    maximum = schema.get("maximum")
    exclusive_min = schema.get("exclusiveMinimum")
    exclusive_max = schema.get("exclusiveMaximum")

    if isinstance(minimum, (int, float)) and exclusive_min is not True:
        edges.append(("minimum", _as_number(minimum, schema_type)))
    if isinstance(exclusive_min, (int, float)) and not isinstance(exclusive_min, bool):
        edges.append(("exclusiveMinimum+1", _as_number(exclusive_min + 1, schema_type)))
    if isinstance(maximum, (int, float)) and exclusive_max is not True:
        edges.append(("maximum", _as_number(maximum, schema_type)))
    if isinstance(exclusive_max, (int, float)) and not isinstance(exclusive_max, bool):
        edges.append(("exclusiveMaximum-1", _as_number(exclusive_max - 1, schema_type)))
    return edges


def _invalid_numeric_edges(schema: dict[str, Any]) -> list[tuple[str, int | float]]:
    schema_type = primary_type(schema)
    if schema_type not in {"integer", "number"}:
        return []
    edges: list[tuple[str, int | float]] = []
    minimum = schema.get("minimum")
    maximum = schema.get("maximum")
    exclusive_min = schema.get("exclusiveMinimum")
    exclusive_max = schema.get("exclusiveMaximum")

    if isinstance(exclusive_min, (int, float)) and not isinstance(exclusive_min, bool):
        edges.append(("at-exclusiveMinimum", _as_number(exclusive_min, schema_type)))
    elif isinstance(minimum, (int, float)):
        delta = 1 if schema_type == "integer" else 0.1
        edges.append(("below-minimum", _as_number(minimum - delta, schema_type)))

    if isinstance(exclusive_max, (int, float)) and not isinstance(exclusive_max, bool):
        edges.append(("at-exclusiveMaximum", _as_number(exclusive_max, schema_type)))
    elif isinstance(maximum, (int, float)):
        delta = 1 if schema_type == "integer" else 0.1
        edges.append(("above-maximum", _as_number(maximum + delta, schema_type)))
    return edges


def _as_number(value: float, schema_type: str) -> int | float:
    if schema_type == "integer":
        return int(value)
    return float(value)


def _negative_case(
    operation: Operation,
    mutated: dict[str, Any],
    expected: tuple[int, ...],
    suffix: str,
    title: str,
    mutation: str,
) -> ContractCase:
    return _case(
        operation,
        mutated,
        kind="negative",
        suffix=suffix,
        title=title,
        expected=expected,
        expect_success=False,
        mutation=mutation,
    )


def _case(
    operation: Operation,
    request: dict[str, Any],
    kind: CaseKind,
    suffix: str,
    title: str,
    expected: tuple[int, ...],
    expect_success: bool,
    mutation: str | None,
) -> ContractCase:
    return ContractCase(
        case_id=f"{operation.operation_id}::{suffix}",
        operation_id=operation.operation_id,
        method=operation.method,
        path_template=operation.path,
        kind=kind,
        title=title,
        path_params=copy.deepcopy(request["path_params"]),
        query=copy.deepcopy(request["query"]),
        headers=copy.deepcopy(request["headers"]),
        body=copy.deepcopy(request["body"]),
        content_type=request["content_type"],
        expected_statuses=expected,
        expect_success=expect_success,
        mutation=mutation,
    )
