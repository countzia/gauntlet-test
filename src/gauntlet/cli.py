"""Command-line interface for gauntlet."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from gauntlet import __version__
from gauntlet.errors import GauntletError, SpecError, UsageError
from gauntlet.generate import generate_cases
from gauntlet.report import (
    render_json,
    render_junit,
    render_markdown,
    render_terminal,
    write_report,
)
from gauntlet.runner import run_suite
from gauntlet.spec import load_spec

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_TARGET = 3


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        if args.command == "list":
            return _cmd_list(args)
        if args.command == "run":
            return _cmd_run(args)
        parser.print_help()
        return EXIT_USAGE
    except GauntletError as exc:
        print(f"gauntlet: {exc}", file=sys.stderr)
        return exc.exit_code
    except BrokenPipeError:
        return EXIT_OK


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gauntlet",
        description=(
            "Run deterministic OpenAPI 3 contract tests against a live API. "
            "Exit codes: 0 pass, 1 contract failure, 2 usage/spec error, 3 target unreachable."
        ),
    )
    parser.add_argument("--version", action="version", version=f"gauntlet {__version__}")
    sub = parser.add_subparsers(dest="command")

    run = sub.add_parser("run", help="Generate cases, call the API, and report drift")
    _add_spec_arg(run)
    run.add_argument(
        "--base-url",
        help="Live API base URL. Defaults to the first servers[] entry when it is absolute.",
    )
    run.add_argument(
        "--header",
        action="append",
        default=[],
        metavar="NAME:VALUE",
        help="Extra request header. Repeatable. Pass API keys here, not in the URL.",
    )
    run.add_argument("--timeout", type=float, default=10.0, help="Per-request timeout in seconds")
    run.add_argument("--sla-ms", type=int, help="Record a breach when latency exceeds this value")
    run.add_argument(
        "--fail-on-sla",
        action="store_true",
        help="Treat SLA breaches as failures (requires --sla-ms)",
    )
    run.add_argument("--skip-negative", action="store_true", help="Run happy-path cases only")
    run.add_argument("--json", dest="json_path", help="Write a JSON report to this path")
    run.add_argument("--junit", dest="junit_path", help="Write a JUnit XML report to this path")
    run.add_argument(
        "--markdown", dest="markdown_path", help="Write a Markdown report to this path"
    )
    run.add_argument("--verbose", action="store_true", help="Print every case title")
    run.add_argument(
        "--quiet",
        action="store_true",
        help="Print only the summary line on success; failures are still listed",
    )

    listing = sub.add_parser("list", help="Print generated cases without calling the API")
    _add_spec_arg(listing)
    listing.add_argument("--skip-negative", action="store_true")
    return parser


def _add_spec_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--spec", required=True, help="Path to an OpenAPI 3.x JSON or YAML file")


def _cmd_list(args: argparse.Namespace) -> int:
    spec = load_spec(args.spec)
    cases = generate_cases(spec, include_negative=not args.skip_negative)
    print(f"{spec.title} {spec.version} · OpenAPI {spec.openapi_version}")
    print(f"{len(spec.operations)} operations, {len(cases)} cases")
    for case in cases:
        expected = ",".join(str(code) for code in case.expected_statuses) or (
            "(no documented status)"
        )
        print(f"  {case.kind:9} {case.case_id}  expect {expected}  {case.title}")
    return EXIT_OK


def _cmd_run(args: argparse.Namespace) -> int:
    if args.fail_on_sla and args.sla_ms is None:
        raise UsageError("--fail-on-sla requires --sla-ms")
    if args.timeout <= 0:
        raise UsageError("--timeout must be positive")

    spec = load_spec(args.spec)
    base_url = _resolve_base_url(args.base_url, spec.servers)
    headers = _parse_headers(args.header)
    cases = generate_cases(spec, include_negative=not args.skip_negative)
    if not cases:
        raise SpecError("No test cases were generated from the spec")

    report = run_suite(
        spec,
        cases,
        base_url=base_url,
        extra_headers=headers,
        timeout=args.timeout,
        sla_ms=args.sla_ms,
        fail_on_sla=args.fail_on_sla,
    )

    if args.quiet and report.summary.failed == 0:
        summary = report.summary
        print(
            f"{summary.passed}/{summary.total} passed, "
            f"{summary.failed} failed, "
            f"{summary.sla_breaches} SLA breach(es)"
        )
    else:
        sys.stdout.write(render_terminal(report, verbose=args.verbose))

    if args.json_path:
        write_report(args.json_path, render_json(report))
    if args.junit_path:
        write_report(args.junit_path, render_junit(report))
    if args.markdown_path:
        write_report(args.markdown_path, render_markdown(report))

    if report.summary.failed:
        return EXIT_FAILED
    return EXIT_OK


def _resolve_base_url(cli_url: str | None, servers: tuple[str, ...]) -> str:
    if cli_url:
        return cli_url
    for server in servers:
        if server.startswith("http://") or server.startswith("https://"):
            return server
    raise UsageError("Pass --base-url; the spec has no absolute servers[].url")


def _parse_headers(raw_headers: list[str]) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for item in raw_headers:
        if ":" not in item:
            raise UsageError(f"Header must look like Name:Value, got {item!r}")
        name, value = item.split(":", 1)
        name = name.strip()
        if not name:
            raise UsageError(f"Header is missing a name: {item!r}")
        parsed[name] = value.strip()
    return parsed
