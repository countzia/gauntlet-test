"""
APISentinel AI - Test Scenario & Payload Generation Engine
Generates multi-dimensional QA test suites:
1. Positive (Happy Path)
2. Boundary Value Analysis (BVA)
3. Negative (Missing Fields & Type Mismatches)
4. Security Edge-Cases (Injection & Fuzzing)
"""

import json
import requests
from typing import List, Dict, Any


def generate_heuristic_test_matrix(spec_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Generates deterministic, industry-standard QA test scenarios from an API Specification.
    """
    test_cases = []
    base_path = spec_data.get("base_path", "")
    endpoints = spec_data.get("endpoints", [])

    for endpoint in endpoints:
        ep_id = endpoint.get("id", "EP")
        method = endpoint.get("method", "GET")
        path = base_path + endpoint.get("path", "")
        params = endpoint.get("parameters", [])
        success_status = endpoint.get("expected_success_status", 200)
        error_status = endpoint.get("expected_error_status", 400)

        # ----------------------------------------------------
        # 1. POSITIVE HAPPY PATH TEST
        # ----------------------------------------------------
        valid_payload = {}
        valid_query = {}
        for p in params:
            val = p.get("example")
            if val is None:
                if p.get("type") == "integer":
                    val = 1
                elif p.get("type") == "email":
                    val = "valid@example.com"
                else:
                    val = "valid_input"
            
            if method in ["POST", "PUT", "PATCH"]:
                valid_payload[p["name"]] = val
            else:
                valid_query[p["name"]] = val

        test_cases.append({
            "test_id": f"{ep_id}-TC01",
            "title": f"Happy Path: Valid Request to {method} {path}",
            "category": "Positive (Happy Path)",
            "method": method,
            "path": path,
            "payload": valid_payload if method in ["POST", "PUT", "PATCH"] else None,
            "query_params": valid_query if method == "GET" else None,
            "expected_status": success_status,
            "description": "Verifies that the API responds successfully when all parameters comply with specifications."
        })

        # ----------------------------------------------------
        # 2. NEGATIVE: MISSING REQUIRED FIELDS
        # ----------------------------------------------------
        for p in params:
            if p.get("required", False) and method in ["POST", "PUT", "PATCH"]:
                bad_payload = valid_payload.copy()
                del bad_payload[p["name"]]
                test_cases.append({
                    "test_id": f"{ep_id}-TC02-{p['name']}-missing",
                    "title": f"Negative: Missing required field '{p['name']}'",
                    "category": "Negative (Schema Validation)",
                    "method": method,
                    "path": path,
                    "payload": bad_payload,
                    "query_params": None,
                    "expected_status": error_status,
                    "description": f"Verifies that omitting the mandatory parameter '{p['name']}' triggers a validation error."
                })

        # ----------------------------------------------------
        # 3. BOUNDARY VALUE ANALYSIS (BVA)
        # ----------------------------------------------------
        for p in params:
            if p.get("type") == "integer" and ("min" in p or "max" in p):
                min_val = p.get("min")
                max_val = p.get("max")

                # Test Min - 1 (Below Boundary)
                if min_val is not None and min_val > 0:
                    bva_below = valid_payload.copy() if method in ["POST", "PUT"] else valid_query.copy()
                    bva_below[p["name"]] = min_val - 1
                    test_cases.append({
                        "test_id": f"{ep_id}-TC03-{p['name']}-bva-below",
                        "title": f"Boundary: '{p['name']}' below minimum allowed ({min_val - 1} < {min_val})",
                        "category": "Boundary Value Analysis (BVA)",
                        "method": method,
                        "path": path,
                        "payload": bva_below if method in ["POST", "PUT"] else None,
                        "query_params": bva_below if method == "GET" else None,
                        "expected_status": error_status,
                        "description": f"Ensures the system rejects values strictly below the lower boundary limit ({min_val})."
                    })

                # Test Max + 1 (Above Boundary)
                if max_val is not None:
                    bva_above = valid_payload.copy() if method in ["POST", "PUT"] else valid_query.copy()
                    bva_above[p["name"]] = max_val + 1
                    test_cases.append({
                        "test_id": f"{ep_id}-TC04-{p['name']}-bva-above",
                        "title": f"Boundary: '{p['name']}' above maximum allowed ({max_val + 1} > {max_val})",
                        "category": "Boundary Value Analysis (BVA)",
                        "method": method,
                        "path": path,
                        "payload": bva_above if method in ["POST", "PUT"] else None,
                        "query_params": bva_above if method == "GET" else None,
                        "expected_status": error_status,
                        "description": f"Ensures the system rejects values strictly exceeding the upper boundary limit ({max_val})."
                    })

        # ----------------------------------------------------
        # 4. SECURITY & INJECTION EDGE-CASES
        # ----------------------------------------------------
        for p in params:
            if p.get("type") == "string":
                # SQL Injection Payload
                sqli_payload = valid_payload.copy() if method in ["POST", "PUT"] else valid_query.copy()
                sqli_payload[p["name"]] = f"admin' OR 1=1--"
                test_cases.append({
                    "test_id": f"{ep_id}-TC05-{p['name']}-sqli",
                    "title": f"Security: SQL Injection payload in '{p['name']}'",
                    "category": "Security & Edge-Case",
                    "method": method,
                    "path": path,
                    "payload": sqli_payload if method in ["POST", "PUT"] else None,
                    "query_params": sqli_payload if method == "GET" else None,
                    "expected_status": error_status,
                    "description": f"Ensures SQL injection syntax in '{p['name']}' is sanitized or rejected securely without 500 error."
                })

                # Reflected XSS Payload
                xss_payload = valid_payload.copy() if method in ["POST", "PUT"] else valid_query.copy()
                xss_payload[p["name"]] = "<script>alert('XSS')</script>"
                test_cases.append({
                    "test_id": f"{ep_id}-TC06-{p['name']}-xss",
                    "title": f"Security: Reflected XSS script payload in '{p['name']}'",
                    "category": "Security & Edge-Case",
                    "method": method,
                    "path": path,
                    "payload": xss_payload if method in ["POST", "PUT"] else None,
                    "query_params": xss_payload if method == "GET" else None,
                    "expected_status": error_status,
                    "description": f"Ensures HTML script tags in '{p['name']}' are rejected or properly sanitized."
                })

    return test_cases


def generate_llm_test_scenarios(spec_json_str: str, api_key: str) -> str:
    """
    Optional live Google Gemini API integration to draft custom complex QA test strategies.
    """
    prompt = f"""
คุณเป็น Senior QA Automation Lead & Test Architect ผู้เชี่ยวชาญ
โปรดวิเคราะห์ API Specification ด้านล่างนี้ และเขียนแผนกลยุทธ์การทดสอบ (QA Test Strategy Plan) เป็นภาษาไทยอย่างมืออาชีพ:

[API Spec]:
{spec_json_str}

กรุณาครอบคลุมหัวข้อดังนี้:
1. Executive Test Strategy (แนวทางการทดสอบและเป้าหมาย)
2. Risk Analysis & High-Priority Test Areas
3. Recommended Non-Functional Tests (Performance, Security, Concurrency)
4. Defect Prevention Advice สำหรับทีมนักพัฒนา
"""
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        resp = requests.post(url, headers=headers, json=payload, timeout=25)
        if resp.status_code == 200:
            result = resp.json()
            return result["candidates"][0]["content"]["parts"][0]["text"]
        return f"❌ Gemini API Error ({resp.status_code}): {resp.text}"
    except Exception as e:
        return f"❌ Gemini API Connection Exception: {str(e)}"
