"""End-to-end runs against the demo API in both modes."""

from __future__ import annotations

from pathlib import Path

from gauntlet.generate import generate_cases
from gauntlet.runner import run_suite
from gauntlet.spec import load_spec


def test_compliant_demo_matches_its_spec(compliant_server, demo_spec: Path) -> None:
    spec = load_spec(demo_spec)
    cases = generate_cases(spec)
    report = run_suite(spec, cases, base_url=compliant_server.base_url)
    failures = [result for result in report.results if not result.passed]
    assert failures == [], "\n".join(f"{item.case.case_id}: {item.failures}" for item in failures)
    assert report.summary.failed == 0
    assert report.summary.total == len(cases)


def test_violating_demo_is_caught(violating_server, demo_spec: Path) -> None:
    spec = load_spec(demo_spec)
    cases = generate_cases(spec)
    report = run_suite(spec, cases, base_url=violating_server.base_url)
    failed_ids = {result.case.case_id for result in report.results if not result.passed}
    assert report.summary.failed > 0
    # Invalid create requests are accepted, required list field is dropped,
    # and item price comes back as a string.
    assert any(case_id.startswith("createItem::") for case_id in failed_ids)
    assert "listItems::happy" in failed_ids
    assert "getItem::happy" in failed_ids


def test_sla_breach_fails_only_when_requested(compliant_server, demo_spec: Path) -> None:
    spec = load_spec(demo_spec)
    cases = generate_cases(spec, include_negative=False)
    warning_only = run_suite(
        spec,
        cases,
        base_url=compliant_server.base_url,
        sla_ms=0,
        fail_on_sla=False,
    )
    assert warning_only.summary.sla_breaches == warning_only.summary.total
    assert warning_only.summary.failed == 0

    gated = run_suite(
        spec,
        cases,
        base_url=compliant_server.base_url,
        sla_ms=0,
        fail_on_sla=True,
    )
    assert gated.summary.failed == gated.summary.total
    assert all(any("SLA" in message for message in result.failures) for result in gated.results)
