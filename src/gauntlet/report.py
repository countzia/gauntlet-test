"""Terminal, JSON, JUnit XML, and Markdown reporters."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from gauntlet.models import CaseResult, RunReport


def render_terminal(report: RunReport, verbose: bool = False) -> str:
    lines = [
        f"gauntlet {report.version}",
        f"spec: {report.spec_title} ({report.spec_path})",
        f"target: {report.base_url}",
        "",
    ]
    for result in report.results:
        mark = "PASS" if result.passed else "FAIL"
        status = result.actual_status if result.actual_status is not None else "-"
        lines.append(
            f"  {mark}  {result.case.case_id}  "
            f"{result.case.method} {result.case.path_template}  "
            f"-> {status}  {result.latency_ms:.1f}ms"
        )
        if verbose or not result.passed:
            lines.append(f"        {result.case.title}")
            for failure in result.failures:
                lines.append(f"        - {failure}")
            if result.sla_breached and report.sla_ms is not None:
                lines.append(f"        - SLA breach: {result.latency_ms:.1f}ms > {report.sla_ms}ms")
    summary = report.summary
    lines.extend(
        [
            "",
            (
                f"{summary.passed}/{summary.total} passed, "
                f"{summary.failed} failed, "
                f"{summary.sla_breaches} SLA breach(es), "
                f"avg {summary.avg_latency_ms:.1f}ms"
            ),
        ]
    )
    return "\n".join(lines) + "\n"


def render_json(report: RunReport) -> str:
    payload = {
        "tool": report.tool,
        "version": report.version,
        "spec_path": report.spec_path,
        "spec_title": report.spec_title,
        "base_url": report.base_url,
        "sla_ms": report.sla_ms,
        "fail_on_sla": report.fail_on_sla,
        "summary": {
            "total": report.summary.total,
            "passed": report.summary.passed,
            "failed": report.summary.failed,
            "sla_breaches": report.summary.sla_breaches,
            "duration_ms": report.summary.duration_ms,
            "avg_latency_ms": report.summary.avg_latency_ms,
        },
        "results": [_result_dict(result) for result in report.results],
    }
    return json.dumps(payload, indent=2, default=str) + "\n"


def render_junit(report: RunReport) -> str:
    suite_time = report.summary.duration_ms / 1000
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<testsuite name="gauntlet" tests="{report.summary.total}" '
            f'failures="{report.summary.failed}" errors="0" time="{suite_time:.3f}">'
        ),
    ]
    for result in report.results:
        case_time = result.latency_ms / 1000
        classname = escape(f"{result.case.method} {result.case.path_template}")
        name = escape(result.case.case_id)
        lines.append(f'  <testcase classname="{classname}" name="{name}" time="{case_time:.3f}">')
        if not result.passed:
            message = escape("; ".join(result.failures) or "failed")
            detail = escape(_failure_detail(result))
            lines.append(f'    <failure message="{message}">{detail}</failure>')
        elif result.sla_breached:
            lines.append(
                "    <system-out>"
                + escape(f"SLA breach: {result.latency_ms:.1f}ms")
                + "</system-out>"
            )
        lines.append("  </testcase>")
    lines.append("</testsuite>")
    return "\n".join(lines) + "\n"


def render_markdown(report: RunReport) -> str:
    status = "PASS" if report.summary.failed == 0 else "FAIL"
    lines = [
        f"## Gauntlet contract report: {status}",
        "",
        f"- Spec: `{report.spec_title}` (`{report.spec_path}`)",
        f"- Target: `{report.base_url}`",
        (
            f"- Result: **{report.summary.passed}/{report.summary.total} passed**, "
            f"{report.summary.failed} failed, {report.summary.sla_breaches} SLA breach(es)"
        ),
        "",
    ]
    failures = [result for result in report.results if not result.passed]
    if failures:
        lines.extend(
            [
                "### Failures",
                "",
                "| Case | Request | Expected | Actual | Detail |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for result in failures:
            expected = ",".join(str(code) for code in result.case.expected_statuses) or "-"
            actual = str(result.actual_status) if result.actual_status is not None else "-"
            detail = _md_cell("; ".join(result.failures))
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md_cell(result.case.case_id),
                        _md_cell(f"{result.case.method} {result.case.path_template}"),
                        _md_cell(expected),
                        _md_cell(actual),
                        detail,
                    ]
                )
                + " |"
            )
        lines.append("")
    else:
        lines.append("All generated cases matched the documented contract.")
        lines.append("")

    lines.extend(
        [
            "<details>",
            "<summary>All cases</summary>",
            "",
            "| Result | Case | Status | Latency |",
            "| --- | --- | --- | --- |",
        ]
    )
    for result in report.results:
        mark = "PASS" if result.passed else "FAIL"
        actual = str(result.actual_status) if result.actual_status is not None else "-"
        lines.append(
            f"| {mark} | {_md_cell(result.case.case_id)} | {actual} | {result.latency_ms:.1f}ms |"
        )
    lines.extend(["", "</details>", ""])
    return "\n".join(lines)


def write_report(path: str | Path, content: str) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content, encoding="utf-8")


def _result_dict(result: CaseResult) -> dict[str, Any]:
    return {
        "case_id": result.case.case_id,
        "operation_id": result.case.operation_id,
        "kind": result.case.kind,
        "title": result.case.title,
        "method": result.case.method,
        "path": result.case.path_template,
        "passed": result.passed,
        "expected_statuses": list(result.case.expected_statuses),
        "actual_status": result.actual_status,
        "latency_ms": result.latency_ms,
        "sla_breached": result.sla_breached,
        "failures": result.failures,
        "request_url": result.request_url,
        "mutation": result.case.mutation,
        "response_body": result.response_body,
    }


def _failure_detail(result: CaseResult) -> str:
    parts = [
        result.case.title,
        f"request: {result.case.method} {result.request_url}",
        *result.failures,
    ]
    return "\n".join(parts)


def _md_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")
