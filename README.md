# 🧪 Gauntlet Test
[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Version](https://img.shields.io/badge/version-1.1.0-green.svg)](CHANGELOG.md)
[![Docker](https://img.shields.io/badge/docker-ready-blue.svg)](Dockerfile)
[![Test Coverage](https://img.shields.io/badge/tests-passing-brightgreen.svg)](tests/)

> **An Automated API QA Test Automation Suite, Multi-Dimensional Scenario Generator & Regression Engine**  
> Designed for Software QA Engineers, SDETs, and Automation Testers to eliminate manual test case writing, enforce latency SLAs, and automate API regression testing in CI/CD pipelines.

---

## 📑 Overview

**APISentinel AI** parses REST API Specifications (JSON / OpenAPI) and automatically synthesizes comprehensive test suites covering **Positive (Happy Path)**, **Negative (Schema Validation)**, **Boundary Value Analysis (BVA)**, and **Security Injection Edge-Cases**. It provides high-speed automated test execution, response SLA verification, interactive visual analytics, and HTML/Markdown report generation.

### 🌟 Core Capabilities

* **Multi-Dimensional Test Generation:** Automatically generates test vectors across 4 critical QA domains:
  * **Happy Path (Positive):** Verifies expected 200/201 HTTP responses with valid payloads.
  * **Negative & Schema:** Validates proper 400/422 handling when mandatory fields are omitted or types mismatch.
  * **Boundary Value Analysis (BVA):** Evaluates extreme inputs (Min, Max, Min-1, Max+1).
  * **Security Fuzzing:** Injects SQL syntax (`admin' OR 1=1--`) and XSS script tags to verify secure backend error handling.
* **Non-Functional SLA Tracking:** Measures per-request latency via high-precision clocks and flags SLA breaches (`> 300ms`).
* **CI/CD Automation Pipeline CLI:** Headless execution via `cli.py` with exit-code gating (Exit Code 0 for Pass, 1 for Fail).
* **Embedded Mock Target API:** Includes a built-in FastAPI mock server (`mock_server.py`) for 100% offline self-contained test execution.
* **Production Reporting:** Exports styled HTML & Markdown QA test execution summaries for stakeholder review.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    A[API Spec<br/>JSON / OpenAPI] --> B[Test Generator<br/>Positive, BVA, Negative, Security]
    B --> C[HTTP Runner Engine<br/>Requests & Monotonic Latency]
    C --> D[Assertion Engine<br/>Status Code, Body, SLA]
    D --> E[Interactive Dashboard<br/>Streamlit UI]
    D --> F[CI/CD CLI Pipeline<br/>HTML / JSON Report]
```

---

## 🚀 Quick Start

### Option A: Local Installation

```bash
# 1. Clone repository
git clone https://github.com/your-org/apisentinel-ai.git
cd apisentinel-ai

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start Mock API Server (in background or separate terminal)
python mock_server.py

# 4. Launch QA Management Dashboard
streamlit run app.py
```

Access the dashboard at `http://localhost:8501`.

---

### Option B: Docker Deployment

```bash
docker-compose up -d --build
```

---

## 💻 CLI Usage for CI/CD Pipelines

APISentinel can be integrated directly into GitHub Actions or GitLab CI to gate merge requests:

```bash
# Run automated test suite against Auth API and export HTML report
python cli.py --spec sample_specs/auth_api.json --url http://127.0.0.1:8000 --report reports/auth_run.html

# Test E-Commerce API with custom SLA threshold (200ms)
python cli.py --spec sample_specs/ecommerce_api.json --sla 200

# Output JSON summary to stdout
python cli.py --spec sample_specs/auth_api.json --json
```

### CLI Arguments:

| Flag | Argument | Description | Default |
| :--- | :--- | :--- | :--- |
| `-s`, `--spec` | `<filepath>` | **Required.** Path to JSON API Specification | None |
| `-u`, `--url` | `<url>` | Target API Base URL | `http://127.0.0.1:8000` |
| `-o`, `--report` | `<filepath>` | Export destination for HTML test report | None |
| `--sla` | `<integer>` | Latency warning threshold in milliseconds | `300` |
| `--json` | Flag | Output test summary as JSON payload | False |

---

## ⚙️ Configuration (`config.yaml`)

```yaml
testing_sla:
  max_latency_ms: 300
  critical_latency_ms: 800
  http_timeout_seconds: 5

generator:
  enable_security_edge_cases: true
  enable_boundary_analysis: true
  enable_type_mismatch_tests: true
```

---

## 🧪 Automated Testing

Verify the test generator and assertion engine:

```bash
pytest tests/
```

---

## 📖 Documentation & Methodology

* [QA Testing Methodology & Test Design Techniques](docs/QA_METHODOLOGY.md)
* [Version Changelog](CHANGELOG.md)

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
