"""Execute generated cases against a live HTTP API."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote

import httpx

from gauntlet.errors import TargetError
from gauntlet.models import ApiSpec, CaseResult, ContractCase, Operation, RunReport, RunSummary
from gauntlet.validate import evaluate_response

USER_AGENT = "gauntlet/0.1.0"


def run_suite(
    spec: ApiSpec,
    cases: list[ContractCase],
    base_url: str,
    extra_headers: dict[str, str] | None = None,
    timeout: float = 10.0,
    sla_ms: int | None = None,
    fail_on_sla: bool = False,
) -> RunReport:
    operations = {operation.operation_id: operation for operation in spec.operations}
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if extra_headers:
        headers.update(extra_headers)

    results: list[CaseResult] = []
    started = time.perf_counter()
    try:
        with httpx.Client(
            base_url=base_url.rstrip("/"), timeout=timeout, headers=headers
        ) as client:
            for case in cases:
                operation = operations[case.operation_id]
                results.append(_run_case(client, operation, case, sla_ms, fail_on_sla))
    except httpx.ConnectError as exc:
        raise TargetError(f"Could not connect to {base_url}: {exc}") from exc
    except httpx.TimeoutException as exc:
        raise TargetError(f"Timed out talking to {base_url}: {exc}") from exc

    duration_ms = (time.perf_counter() - started) * 1000
    passed = sum(1 for result in results if result.passed)
    sla_breaches = sum(1 for result in results if result.sla_breached)
    latencies = [result.latency_ms for result in results]
    avg = sum(latencies) / len(latencies) if latencies else 0.0
    summary = RunSummary(
        total=len(results),
        passed=passed,
        failed=len(results) - passed,
        sla_breaches=sla_breaches,
        duration_ms=round(duration_ms, 2),
        avg_latency_ms=round(avg, 2),
    )
    from gauntlet import __version__

    return RunReport(
        tool="gauntlet",
        version=__version__,
        spec_path=spec.source_path,
        spec_title=spec.title,
        base_url=base_url,
        summary=summary,
        results=results,
        sla_ms=sla_ms,
        fail_on_sla=fail_on_sla,
    )


def _run_case(
    client: httpx.Client,
    operation: Operation,
    case: ContractCase,
    sla_ms: int | None,
    fail_on_sla: bool,
) -> CaseResult:
    url = _render_path(case.path_template, case.path_params)
    request_headers = dict(case.headers)
    if case.content_type and case.body is not None:
        request_headers["Content-Type"] = case.content_type

    started = time.perf_counter()
    try:
        response = client.request(
            case.method,
            url,
            params=_query_params(case.query),
            headers=request_headers,
            json=case.body if case.body is not None else None,
        )
        latency_ms = (time.perf_counter() - started) * 1000
    except httpx.ConnectError:
        raise
    except httpx.TimeoutException:
        latency_ms = (time.perf_counter() - started) * 1000
        return CaseResult(
            case=case,
            passed=False,
            actual_status=None,
            latency_ms=round(latency_ms, 2),
            failures=[f"request timed out after {client.timeout}s"],
            request_url=url,
            response_headers={},
            response_body=None,
        )
    except httpx.HTTPError as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        return CaseResult(
            case=case,
            passed=False,
            actual_status=None,
            latency_ms=round(latency_ms, 2),
            failures=[f"HTTP error: {exc}"],
            request_url=url,
            response_headers={},
            response_body=None,
        )

    header_map = {key: value for key, value in response.headers.items()}
    failures, parsed = evaluate_response(
        operation, case, response.status_code, header_map, response.text
    )
    sla_breached = sla_ms is not None and latency_ms > sla_ms
    if sla_breached and fail_on_sla:
        failures.append(f"latency {latency_ms:.1f}ms exceeded SLA of {sla_ms}ms")

    return CaseResult(
        case=case,
        passed=not failures,
        actual_status=response.status_code,
        latency_ms=round(latency_ms, 2),
        failures=failures,
        request_url=str(response.request.url),
        response_headers=header_map,
        response_body=parsed,
        sla_breached=sla_breached,
    )


def _render_path(template: str, path_params: dict[str, Any]) -> str:
    rendered = template
    for name, value in path_params.items():
        rendered = rendered.replace("{" + name + "}", quote(str(value), safe=""))
    return rendered


def _query_params(query: dict[str, Any]) -> dict[str, str]:
    encoded: dict[str, str] = {}
    for key, value in query.items():
        if isinstance(value, bool):
            encoded[key] = "true" if value else "false"
        else:
            encoded[key] = str(value)
    return encoded
