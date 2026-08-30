#!/usr/bin/env python3
"""
APISentinel AI - Automated CI/CD Test Pipeline CLI
Author: QA Engineering Team
Version: 1.1.0

Usage:
  python cli.py --spec sample_specs/auth_api.json [--url http://127.0.0.1:8000] [--report report.html]
"""

import argparse
import sys
import os
import json
from generator import generate_heuristic_test_matrix
from runner import execute_test_suite, generate_html_report


def main():
    parser = argparse.ArgumentParser(
        description="APISentinel AI: Automated API QA Test Runner & CI/CD Pipeline Engine",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("-s", "--spec", required=True, help="Path to API Specification file (.json)")
    parser.add_argument("-u", "--url", default="http://127.0.0.1:8000", help="Target API Base URL (default: http://127.0.0.1:8000)")
    parser.add_argument("-o", "--report", help="Export HTML test execution report path (e.g. reports/test_run.html)")
    parser.add_argument("--sla", type=int, default=300, help="Maximum allowed response latency in ms (default: 300)")
    parser.add_argument("--json", action="store_true", help="Output summary in JSON format to stdout")

    args = parser.parse_args()

    if not os.path.exists(args.spec):
        print(f"[!] Error: API Spec file not found: {args.spec}", file=sys.stderr)
        sys.exit(1)

    with open(args.spec, "r", encoding="utf-8") as f:
        spec_data = json.load(f)

    api_name = spec_data.get("api_name", "Target API")
    test_cases = generate_heuristic_test_matrix(spec_data)

    print(f"\n=======================================================")
    print(f"  APISENTINEL AI: AUTOMATED TEST RUNNER (v1.1.0)")
    print(f"=======================================================")
    print(f"[*] Target API: {api_name}")
    print(f"[*] Base URL: {args.url}")
    print(f"[*] Total Scenarios Generated: {len(test_cases)}")
    print(f"[*] Executing Test Suite against target...\n")

    df, summary = execute_test_suite(test_cases, args.url, args.sla)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for _, row in df.iterrows():
            print(f"  [{row['Result']}] {row['Test ID']} | {row['Title']} ({row['Latency (ms)']} ms)")

        print(f"\n=======================================================")
        print(f"  TEST EXECUTION SUMMARY")
        print(f"=======================================================")
        print(f"[*] Total Tests: {summary['total_tests']}")
        print(f"[*] Passed:      {summary['passed']}")
        print(f"[*] Failed:      {summary['failed']}")
        print(f"[*] Pass Rate:   {summary['pass_rate']}%")
        print(f"[*] Avg Latency: {summary['avg_latency_ms']} ms")
        print(f"[*] SLA Breaches:{summary['sla_breaches']}")

    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        html_content = generate_html_report(df, summary, api_name)
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(html_content)
        print(f"\n[+] HTML Test Execution Report exported to: {args.report}")

    # Return non-zero exit code if tests failed (for CI/CD gating)
    if summary["failed"] > 0:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
