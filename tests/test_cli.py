"""CLI exit codes and usage errors."""

from __future__ import annotations

from pathlib import Path

from gauntlet.cli import EXIT_FAILED, EXIT_OK, EXIT_TARGET, EXIT_USAGE, main


def test_list_succeeds_on_real_openapi(demo_spec: Path, capsys) -> None:
    code = main(["list", "--spec", str(demo_spec)])
    captured = capsys.readouterr()
    assert code == EXIT_OK
    assert "operations" in captured.out
    assert "happy" in captured.out


def test_legacy_spec_exits_with_usage_error(capsys) -> None:
    path = Path(__file__).resolve().parent / "fixtures" / "legacy_endpoints.json"
    code = main(["list", "--spec", str(path)])
    captured = capsys.readouterr()
    assert code == EXIT_USAGE
    assert "OpenAPI" in captured.err or "custom" in captured.err


def test_unreachable_target_exits_with_target_error(fixture_spec: Path, capsys) -> None:
    code = main(["run", "--spec", str(fixture_spec), "--base-url", "http://127.0.0.1:1"])
    captured = capsys.readouterr()
    assert code == EXIT_TARGET
    assert "Could not connect" in captured.err


def test_fail_on_sla_requires_sla_flag(demo_spec: Path, capsys) -> None:
    code = main(
        [
            "run",
            "--spec",
            str(demo_spec),
            "--base-url",
            "http://127.0.0.1:8000",
            "--fail-on-sla",
        ]
    )
    captured = capsys.readouterr()
    assert code == EXIT_USAGE
    assert "--sla-ms" in captured.err


def test_run_against_compliant_demo_exits_zero(compliant_server, demo_spec: Path, tmp_path: Path):
    json_path = tmp_path / "report.json"
    junit_path = tmp_path / "report.xml"
    markdown_path = tmp_path / "report.md"
    code = main(
        [
            "run",
            "--spec",
            str(demo_spec),
            "--base-url",
            compliant_server.base_url,
            "--json",
            str(json_path),
            "--junit",
            str(junit_path),
            "--markdown",
            str(markdown_path),
        ]
    )
    assert code == EXIT_OK
    assert json_path.is_file()
    assert junit_path.is_file()
    assert markdown_path.is_file()
    assert '"failed": 0' in json_path.read_text(encoding="utf-8")


def test_run_against_violating_demo_exits_one(violating_server, demo_spec: Path, capsys) -> None:
    code = main(
        [
            "run",
            "--spec",
            str(demo_spec),
            "--base-url",
            violating_server.base_url,
        ]
    )
    captured = capsys.readouterr()
    assert code == EXIT_FAILED
    assert "FAIL" in captured.out
