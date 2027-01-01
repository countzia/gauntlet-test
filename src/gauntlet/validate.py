"""Assert that a live response matches the OpenAPI contract."""

from __future__ import annotations

import json
from typing import Any

from gauntlet.models import ContractCase, Operation
from gauntlet.schema import iter_schema_errors
from gauntlet.spec import json_media, response_for_status


def evaluate_response(
    operation: Operation,
    case: ContractCase,
    status: int,
    headers: dict[str, str],
    body_text: str,
) -> tuple[list[str], Any]:
    failures: list[str] = []
    parsed_body = _parse_body(body_text)

    if case.expected_statuses:
        if status not in case.expected_statuses:
            expected = ", ".join(str(code) for code in case.expected_statuses)
            failures.append(f"expected status {expected}, got {status}")
    elif case.expect_success:
        if not (200 <= status < 300):
            failures.append(f"expected a documented 2xx status, got {status}")
    else:
        if 200 <= status < 300:
            failures.append(f"API accepted invalid input with status {status}")
        else:
            failures.append(
                f"spec documents no 4xx response for this operation; API returned {status}"
            )

    documented = response_for_status(operation, status)
    if documented is None and case.expected_statuses and status in case.expected_statuses:
        # Status matched our expectation list, but lookup failed. Treat as undocumented.
        documented = None

    if documented is None:
        if not any(item.startswith("expected status") for item in failures):
            failures.append(f"status {status} is not documented for {operation.operation_id}")
        return failures, parsed_body

    media = json_media(documented.content)
    if media is None:
        return failures, parsed_body

    content_type = _header(headers, "content-type")
    if body_text and content_type and "json" not in content_type.lower():
        failures.append(f"expected a JSON response body, Content-Type was {content_type!r}")

    if media.schema is None:
        return failures, parsed_body

    if parsed_body is _UNPARSED:
        failures.append("response body is not valid JSON")
        return failures, body_text

    for message in iter_schema_errors(parsed_body, media.schema):
        failures.append(f"response schema: {message}")
    return failures, parsed_body


_UNPARSED = object()


def _parse_body(body_text: str) -> Any:
    if body_text == "":
        return None
    try:
        return json.loads(body_text)
    except json.JSONDecodeError:
        return _UNPARSED


def _header(headers: dict[str, str], name: str) -> str | None:
    target = name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value
    return None
