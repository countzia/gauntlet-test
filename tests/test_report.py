"""Reporters must stay readable and escape untrusted content."""

from __future__ import annotations

from gauntlet.models import CaseResult, ContractCase, RunReport, RunSummary
from gauntlet.report import render_json, render_junit, render_markdown, render_terminal


def _sample_report(failed: bool = True) -> RunReport:
    case = ContractCase(
        case_id="createItem::happy",
        operation_id="createItem",
        method="POST",
        path_template="/items",
        kind="happy",
        title="Happy path POST /items",
        path_params={},
        query={},
        headers={},
        body={"name": "<script>alert(1)</script>"},
        content_type="application/json",
        expected_statuses=(201,),
        expect_success=True,
    )
    result = CaseResult(
        case=case,
        passed=not failed,
        actual_status=500 if failed else 201,
        latency_ms=12.5,
        failures=["expected status 201, got 500"] if failed else [],
        request_url="http://127.0.0.1:8000/items",
        response_headers={"content-type": "application/json"},
        response_body={"error": "boom & crash"},
    )
    return RunReport(
        tool="gauntlet",
        version="0.1.0",
        spec_path="openapi.yaml",
        spec_title="Demo",
        base_url="http://127.0.0.1:8000",
        summary=RunSummary(
            total=1,
            passed=0 if failed else 1,
            failed=1 if failed else 0,
            sla_breaches=0,
            duration_ms=12.5,
            avg_latency_ms=12.5,
        ),
        results=[result],
        sla_ms=None,
        fail_on_sla=False,
    )


def test_terminal_lists_failures() -> None:
    text = render_terminal(_sample_report())
    assert "FAIL" in text
    assert "expected status 201, got 500" in text


def test_json_report_contains_summary_and_case() -> None:
    payload = render_json(_sample_report())
    assert '"failed": 1' in payload
    assert "createItem::happy" in payload


def test_junit_escapes_xml_and_records_failure() -> None:
    xml = render_junit(_sample_report())
    assert "<failure" in xml
    assert "expected status 201, got 500" in xml
    evil = _sample_report()
    evil.results[0].failures = ['bad <tag> & "quote"']
    escaped = render_junit(evil)
    assert "<tag>" not in escaped
    assert "&lt;tag&gt;" in escaped
    assert "&amp;" in escaped


def test_markdown_escapes_table_pipes() -> None:
    report = _sample_report()
    report.results[0].failures = ["value | injected"]
    markdown = render_markdown(report)
    assert "FAIL" in markdown
    assert "value \\| injected" in markdown
