"""
APISentinel AI - HTTP Test Execution & Assertion Engine
Executes automated test cases against target API endpoints with latency & schema SLA checks.
"""

import time
import requests
import pandas as pd
from typing import List, Dict, Any, Tuple


def execute_test_case(tc: Dict[str, Any], base_url: str, sla_max_ms: int = 300) -> Dict[str, Any]:
    """
    Executes a single test case, performs assertions, and returns detailed result metrics.
    """
    method = tc["method"].upper()
    url = f"{base_url.rstrip('/')}{tc['path']}"
    payload = tc.get("payload")
    query_params = tc.get("query_params")
    expected_status = tc["expected_status"]

    start_time = time.perf_counter()
    actual_status = None
    response_body = None
    error_detail = None
    is_passed = False
    sla_status = "PASS"

    try:
        if method == "GET":
            resp = requests.get(url, params=query_params, timeout=5)
        elif method == "POST":
            resp = requests.post(url, json=payload, timeout=5)
        elif method == "PUT":
            resp = requests.put(url, json=payload, timeout=5)
        elif method == "DELETE":
            resp = requests.delete(url, timeout=5)
        else:
            resp = requests.request(method, url, json=payload, timeout=5)

        end_time = time.perf_counter()
        latency_ms = round((end_time - start_time) * 1000, 2)
        actual_status = resp.status_code

        try:
            response_body = resp.json()
        except Exception:
            response_body = resp.text[:200]

        # Status Code Assertion
        if actual_status == expected_status:
            is_passed = True
        elif tc.get("category") in ["Negative (Schema Validation)", "Boundary Value Analysis (BVA)", "Security & Edge-Case"]:
            if expected_status >= 400 and actual_status in [400, 401, 403, 422]:
                is_passed = True
            else:
                error_detail = f"Status mismatch: Expected client error {expected_status}, received {actual_status}"
        else:
            error_detail = f"Status mismatch: Expected {expected_status}, received {actual_status}"

        # Latency SLA check
        if latency_ms > sla_max_ms:
            sla_status = f"SLA WARNING ({latency_ms}ms > {sla_max_ms}ms)"

    except requests.exceptions.ConnectionError:
        end_time = time.perf_counter()
        latency_ms = round((end_time - start_time) * 1000, 2)
        actual_status = 0
        error_detail = f"Connection refused at {url}. Target API server offline."
        is_passed = False
    except requests.exceptions.Timeout:
        end_time = time.perf_counter()
        latency_ms = 5000.0
        actual_status = 0
        error_detail = "Request timed out after 5.0 seconds."
        is_passed = False
    except Exception as e:
        end_time = time.perf_counter()
        latency_ms = round((end_time - start_time) * 1000, 2)
        actual_status = 0
        error_detail = f"Execution error: {str(e)}"
        is_passed = False

    return {
        "Test ID": tc["test_id"],
        "Title": tc["title"],
        "Category": tc["category"],
        "Method": method,
        "Endpoint": tc["path"],
        "Expected Status": expected_status,
        "Actual Status": actual_status,
        "Result": "✅ PASS" if is_passed else "❌ FAIL",
        "Latency (ms)": latency_ms,
        "SLA Status": sla_status,
        "Payload": str(payload) if payload else (str(query_params) if query_params else "-"),
        "Response Body": str(response_body) if response_body else "-",
        "Error Detail": error_detail if error_detail else "None"
    }


def execute_test_suite(test_cases: List[Dict[str, Any]], base_url: str, sla_max_ms: int = 300) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Executes an entire suite of test cases and aggregates summary metrics.
    """
    results = []
    for tc in test_cases:
        res = execute_test_case(tc, base_url, sla_max_ms)
        results.append(res)

    df = pd.DataFrame(results)
    
    total = len(df)
    passed = len(df[df["Result"] == "✅ PASS"])
    failed = total - passed
    pass_rate = round((passed / total * 100), 1) if total > 0 else 0
    avg_latency = round(df["Latency (ms)"].mean(), 2) if not df.empty else 0
    sla_breaches = len(df[df["SLA Status"].str.contains("SLA WARNING")])

    summary = {
        "total_tests": total,
        "passed": passed,
        "failed": failed,
        "pass_rate": pass_rate,
        "avg_latency_ms": avg_latency,
        "sla_breaches": sla_breaches
    }

    return df, summary


def generate_html_report(df: pd.DataFrame, summary: Dict[str, Any], api_name: str) -> str:
    """
    Generates a production-ready HTML test execution report.
    """
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>APISentinel Test Execution Report - {api_name}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 40px; background: #0f172a; color: #f8fafc; }}
        .header {{ border-bottom: 2px solid #334155; padding-bottom: 20px; margin-bottom: 30px; }}
        .title {{ font-size: 28px; font-weight: bold; color: #38bdf8; }}
        .subtitle {{ font-size: 14px; color: #94a3b8; margin-top: 5px; }}
        .metrics-grid {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 15px; margin-bottom: 30px; }}
        .card {{ background: #1e293b; padding: 20px; border-radius: 8px; border: 1px solid #334155; text-align: center; }}
        .card-value {{ font-size: 24px; font-weight: bold; margin-top: 8px; }}
        .val-pass {{ color: #4ade80; }}
        .val-fail {{ color: #f87171; }}
        .val-info {{ color: #38bdf8; }}
        table {{ width: 100%; border-collapse: collapse; background: #1e293b; border-radius: 8px; overflow: hidden; }}
        th, td {{ padding: 12px 16px; text-align: left; border-bottom: 1px solid #334155; font-size: 13px; }}
        th {{ background: #0f172a; color: #94a3b8; font-weight: 600; text-transform: uppercase; }}
        .badge-pass {{ background: #064e3b; color: #34d399; padding: 4px 8px; border-radius: 4px; font-weight: bold; }}
        .badge-fail {{ background: #7f1d1d; color: #f87171; padding: 4px 8px; border-radius: 4px; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="header">
        <div class="title">🧪 APISentinel Test Execution Report</div>
        <div class="subtitle">Target Service: {api_name} | Generated by APISentinel Automation Engine v1.1.0</div>
    </div>

    <div class="metrics-grid">
        <div class="card"><div>Total Tests</div><div class="card-value val-info">{summary['total_tests']}</div></div>
        <div class="card"><div>Passed</div><div class="card-value val-pass">{summary['passed']}</div></div>
        <div class="card"><div>Failed</div><div class="card-value val-fail">{summary['failed']}</div></div>
        <div class="card"><div>Pass Rate</div><div class="card-value {'val-pass' if summary['pass_rate'] >= 90 else 'val-fail'}">{summary['pass_rate']}%</div></div>
        <div class="card"><div>Avg Latency</div><div class="card-value val-info">{summary['avg_latency_ms']} ms</div></div>
    </div>

    <table>
        <thead>
            <tr>
                <th>Test ID</th>
                <th>Title</th>
                <th>Category</th>
                <th>Method</th>
                <th>Expected</th>
                <th>Actual</th>
                <th>Latency</th>
                <th>Status</th>
            </tr>
        </thead>
        <tbody>
"""
    for _, row in df.iterrows():
        badge_cls = "badge-pass" if "PASS" in str(row["Result"]) else "badge-fail"
        html += f"""            <tr>
                <td><code>{row['Test ID']}</code></td>
                <td>{row['Title']}</td>
                <td>{row['Category']}</td>
                <td><strong>{row['Method']}</strong></td>
                <td><code>{row['Expected Status']}</code></td>
                <td><code>{row['Actual Status']}</code></td>
                <td>{row['Latency (ms)']} ms</td>
                <td><span class="{badge_cls}">{row['Result']}</span></td>
            </tr>\n"""

    html += """        </tbody>
    </table>
</body>
</html>"""
    return html
