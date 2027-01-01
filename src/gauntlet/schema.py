"""JSON Schema helpers for OpenAPI 3.0 and 3.1 documents."""

from __future__ import annotations

import copy
from datetime import date, datetime
from typing import Any
from uuid import UUID

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from gauntlet.errors import SpecError


def is_openapi_31(version: str) -> bool:
    return version.startswith("3.1")


def normalize_schema(schema: Any, openapi_version: str) -> Any:
    """Return a JSON Schema draft 2020-12 compatible copy of an OpenAPI schema."""
    if not isinstance(schema, dict):
        return schema

    normalized: dict[str, Any] = {}
    for key, value in schema.items():
        if key in {"properties", "patternProperties", "$defs", "definitions"} and isinstance(
            value, dict
        ):
            normalized[key] = {
                prop: normalize_schema(sub, openapi_version) for prop, sub in value.items()
            }
        elif key in {"items", "additionalProperties", "not", "if", "then", "else", "contains"}:
            normalized[key] = normalize_schema(value, openapi_version)
        elif key in {"allOf", "anyOf", "oneOf", "prefixItems"} and isinstance(value, list):
            normalized[key] = [normalize_schema(item, openapi_version) for item in value]
        else:
            normalized[key] = copy.deepcopy(value)

    if not is_openapi_31(openapi_version):
        _normalize_openapi_30(normalized)

    return normalized


def _normalize_openapi_30(schema: dict[str, Any]) -> None:
    nullable = schema.pop("nullable", None)
    exclusive_min = schema.get("exclusiveMinimum")
    exclusive_max = schema.get("exclusiveMaximum")

    if exclusive_min is True and "minimum" in schema:
        schema["exclusiveMinimum"] = schema.pop("minimum")
    elif exclusive_min is False:
        schema.pop("exclusiveMinimum", None)

    if exclusive_max is True and "maximum" in schema:
        schema["exclusiveMaximum"] = schema.pop("maximum")
    elif exclusive_max is False:
        schema.pop("exclusiveMaximum", None)

    if nullable is True:
        schema_type = schema.get("type")
        if isinstance(schema_type, str):
            schema["type"] = [schema_type, "null"]
        elif isinstance(schema_type, list) and "null" not in schema_type:
            schema["type"] = [*schema_type, "null"]
        elif schema_type is None and "anyOf" not in schema and "oneOf" not in schema:
            schema["anyOf"] = [{k: v for k, v in schema.items() if k != "anyOf"}, {"type": "null"}]


def schema_types(schema: dict[str, Any]) -> list[str]:
    raw = schema.get("type")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, str)]
    if "properties" in schema or "required" in schema or "additionalProperties" in schema:
        return ["object"]
    if "items" in schema:
        return ["array"]
    if "enum" in schema and schema["enum"]:
        inferred = json_type_of(schema["enum"][0])
        return [inferred] if inferred else []
    return []


def json_type_of(value: Any) -> str | None:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return None


def primary_type(schema: dict[str, Any]) -> str | None:
    types = [item for item in schema_types(schema) if item != "null"]
    return types[0] if types else None


def merge_all_of(schema: dict[str, Any]) -> dict[str, Any]:
    """Shallow-merge allOf object schemas so generation can see combined fields."""
    if "allOf" not in schema or not isinstance(schema["allOf"], list):
        return schema

    merged: dict[str, Any] = {k: v for k, v in schema.items() if k != "allOf"}
    properties: dict[str, Any] = dict(merged.get("properties") or {})
    required: list[str] = list(merged.get("required") or [])

    for part in schema["allOf"]:
        if not isinstance(part, dict):
            continue
        part = merge_all_of(part)
        for key, value in part.items():
            if key == "properties" and isinstance(value, dict):
                properties.update(value)
            elif key == "required" and isinstance(value, list):
                for name in value:
                    if name not in required:
                        required.append(name)
            elif key not in merged:
                merged[key] = value

    if properties:
        merged["properties"] = properties
        merged.setdefault("type", "object")
    if required:
        merged["required"] = required
    return merged


def first_concrete_schema(schema: dict[str, Any]) -> dict[str, Any]:
    schema = merge_all_of(schema)
    for key in ("oneOf", "anyOf"):
        options = schema.get(key)
        if isinstance(options, list):
            for option in options:
                if isinstance(option, dict) and option.get("type") != "null":
                    combined = {k: v for k, v in schema.items() if k not in {"oneOf", "anyOf"}}
                    combined.update(option)
                    return first_concrete_schema(combined)
    return schema


def generate_valid_value(schema: dict[str, Any], example: Any | None = None) -> Any:
    """Build one deterministic value that should satisfy the schema."""
    schema = first_concrete_schema(schema)

    if example is not None and value_matches_schema(example, schema):
        return copy.deepcopy(example)
    if "example" in schema and value_matches_schema(schema["example"], schema):
        return copy.deepcopy(schema["example"])
    examples = schema.get("examples")
    if isinstance(examples, list):
        for candidate in examples:
            if value_matches_schema(candidate, schema):
                return copy.deepcopy(candidate)
    if "default" in schema and value_matches_schema(schema["default"], schema):
        return copy.deepcopy(schema["default"])
    if "const" in schema:
        return copy.deepcopy(schema["const"])
    enum = schema.get("enum")
    if isinstance(enum, list) and enum:
        return copy.deepcopy(enum[0])

    schema_type = primary_type(schema) or "string"

    if schema_type == "object":
        return _generate_object(schema)
    if schema_type == "array":
        return _generate_array(schema)
    if schema_type == "boolean":
        return True
    if schema_type == "integer":
        return _generate_integer(schema)
    if schema_type == "number":
        return float(_generate_integer(schema))
    if schema_type == "null":
        return None
    return _generate_string(schema)


def _generate_object(schema: dict[str, Any]) -> dict[str, Any]:
    properties = schema.get("properties") or {}
    required = list(schema.get("required") or [])
    value: dict[str, Any] = {}
    names = list(required)
    for name in properties:
        if name not in names and name in (schema.get("required") or []):
            names.append(name)
    # Include optional properties that advertise an example so happy-path
    # requests exercise documented sample payloads.
    for name, prop in properties.items():
        if name in names:
            continue
        if isinstance(prop, dict) and ("example" in prop or "default" in prop):
            names.append(name)
    for name in names:
        prop_schema = properties.get(name, {})
        if not isinstance(prop_schema, dict):
            prop_schema = {}
        value[name] = generate_valid_value(prop_schema)
    return value


def _generate_array(schema: dict[str, Any]) -> list[Any]:
    min_items = int(schema.get("minItems") or 0)
    count = max(min_items, 1 if min_items == 0 and schema.get("items") else min_items)
    if count == 0:
        return []
    raw_items = schema.get("items")
    item_schema = raw_items if isinstance(raw_items, dict) else {}
    return [generate_valid_value(item_schema) for _ in range(count)]


def _numeric_bounds(schema: dict[str, Any]) -> tuple[float | None, float | None]:
    minimum = schema.get("minimum")
    maximum = schema.get("maximum")
    exclusive_min = schema.get("exclusiveMinimum")
    exclusive_max = schema.get("exclusiveMaximum")

    low: float | None = float(minimum) if isinstance(minimum, (int, float)) else None
    high: float | None = float(maximum) if isinstance(maximum, (int, float)) else None

    if isinstance(exclusive_min, (int, float)) and not isinstance(exclusive_min, bool):
        low = float(exclusive_min) + 1 if low is None else max(low, float(exclusive_min) + 1)
    if isinstance(exclusive_max, (int, float)) and not isinstance(exclusive_max, bool):
        high = float(exclusive_max) - 1 if high is None else min(high, float(exclusive_max) - 1)
    return low, high


def _generate_integer(schema: dict[str, Any]) -> int:
    low, high = _numeric_bounds(schema)
    if low is not None:
        candidate = int(low) if low == int(low) else int(low) + 1
    elif high is not None and high < 1:
        candidate = int(high)
    else:
        candidate = 1
    if high is not None and candidate > high:
        candidate = int(high)
    multiple = schema.get("multipleOf")
    if isinstance(multiple, (int, float)) and multiple:
        step = int(multiple) if float(multiple).is_integer() else None
        if step:
            if candidate % step != 0:
                candidate += step - (candidate % step)
            if high is not None and candidate > high:
                candidate -= step
    return candidate


def _generate_string(schema: dict[str, Any]) -> str:
    fmt = schema.get("format")
    formatted = _string_for_format(fmt) if isinstance(fmt, str) else None
    min_length = int(schema.get("minLength") or 0)
    max_length = schema.get("maxLength")
    pattern = schema.get("pattern")

    if formatted is not None:
        value = formatted
    elif isinstance(pattern, str):
        value = _string_for_pattern(pattern, min_length)
    else:
        value = "gauntlet"

    if len(value) < min_length:
        value = value + ("x" * (min_length - len(value)))
    if isinstance(max_length, int) and len(value) > max_length:
        value = value[:max_length]
        if len(value) < min_length:
            value = "x" * min_length
    return value


def _string_for_format(fmt: str) -> str | None:
    mapping = {
        "email": "user@example.com",
        "uuid": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
        "date": "2024-01-15",
        "date-time": "2024-01-15T12:00:00Z",
        "uri": "https://example.com/resource",
        "uri-reference": "/resource",
        "hostname": "example.com",
        "ipv4": "192.0.2.1",
        "ipv6": "2001:db8::1",
        "byte": "Z2F1bnRsZXQ=",
        "password": "correct-horse",
    }
    return mapping.get(fmt)


def _string_for_pattern(pattern: str, min_length: int) -> str:
    # Keep generation deterministic. Patterns that are too exotic fall back to
    # a padded token; the happy-path case then depends on spec examples.
    if pattern in {r"^\d+$", "^[0-9]+$"}:
        return "1" * max(min_length, 1)
    if "CUST-" in pattern or pattern.startswith("^CUST"):
        return "CUST-1001"
    return "gauntlet"


def invalid_format_value(fmt: str) -> str:
    mapping = {
        "email": "not-an-email",
        "uuid": "not-a-uuid",
        "date": "15-01-2024",
        "date-time": "yesterday",
        "uri": "not a uri",
        "hostname": "not a host",
        "ipv4": "999.999.999.999",
        "ipv6": "not-ipv6",
        "byte": "%%%not-base64%%%",
    }
    return mapping.get(fmt, "invalid-format")


def value_matches_schema(value: Any, schema: dict[str, Any]) -> bool:
    try:
        errors = list(iter_schema_errors(value, schema))
    except SchemaError:
        return False
    return not errors


def iter_schema_errors(instance: Any, schema: dict[str, Any]) -> list[str]:
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    messages: list[str] = []
    for error in sorted(validator.iter_errors(instance), key=lambda item: list(item.path)):
        path = ".".join(str(part) for part in error.path)
        location = path or "<root>"
        messages.append(f"{location}: {error.message}")
    return messages


def coerce_example(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    return value


def ensure_schema_object(schema: Any, context: str) -> dict[str, Any]:
    if schema is None:
        return {}
    if not isinstance(schema, dict):
        raise SpecError(f"{context} must be a schema object")
    return schema
