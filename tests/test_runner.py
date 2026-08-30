"""
Unit Tests for APISentinel AI Engine
Run with: pytest tests/
"""

import os
import sys
import pytest

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from generator import generate_heuristic_test_matrix
from runner import execute_test_case


@pytest.fixture
def sample_spec():
    return {
        "api_name": "Test Auth Service",
        "base_path": "/api/v1/auth",
        "endpoints": [
            {
                "id": "AUTH-01",
                "path": "/login",
                "method": "POST",
                "parameters": [
                    {"name": "username", "type": "string", "required": True, "example": "testuser"},
                    {"name": "password", "type": "string", "required": True, "example": "pass123"}
                ],
                "expected_success_status": 200,
                "expected_error_status": 401
            }
        ]
    }


def test_generate_positive_scenario(sample_spec):
    test_cases = generate_heuristic_test_matrix(sample_spec)
    positive_tc = [tc for tc in test_cases if tc["category"] == "Positive (Happy Path)"]
    assert len(positive_tc) == 1
    assert positive_tc[0]["expected_status"] == 200
    assert positive_tc[0]["payload"]["username"] == "testuser"


def test_generate_missing_field_scenario(sample_spec):
    test_cases = generate_heuristic_test_matrix(sample_spec)
    missing_tc = [tc for tc in test_cases if "missing" in tc["test_id"]]
    assert len(missing_tc) == 2  # username and password missing tests


def test_generate_security_injection_scenario(sample_spec):
    test_cases = generate_heuristic_test_matrix(sample_spec)
    sec_tc = [tc for tc in test_cases if tc["category"] == "Security & Edge-Case"]
    assert len(sec_tc) >= 2  # SQLi and XSS payloads


def test_execute_offline_connection_failure():
    dummy_tc = {
        "test_id": "DUMMY-01",
        "title": "Dummy Test",
        "category": "Positive",
        "method": "GET",
        "path": "/non-existent",
        "expected_status": 200
    }
    # Testing against an offline port should return FAIL gracefully
    result = execute_test_case(dummy_tc, "http://127.0.0.1:9999", sla_max_ms=300)
    assert result["Result"] == "❌ FAIL"
    assert result["Actual Status"] == 0
    assert "Connection refused" in result["Error Detail"]
