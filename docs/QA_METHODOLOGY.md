# APISentinel AI: Software QA Testing Methodology & Specification

This document outlines the test design techniques, boundary analysis logic, and automation architecture implemented within **APISentinel AI**.

---

## 1. Test Design Techniques Implemented

```mermaid
flowchart TD
    subgraph Test Case Generation Dimensions
        A[API Specification] --> B[1. Positive / Happy Path]
        A --> C[2. Negative & Schema Validation]
        A --> D[3. Boundary Value Analysis - BVA]
        A --> E[4. Security & Payload Fuzzing]
    end

    subgraph Automation Execution
        B --> R[HTTP Runner Engine]
        C --> R
        D --> R
        E --> R
        R --> SLA[Latency SLA Assertions]
        R --> Schema[Status Code Assertions]
    end
```

### 1.1 Boundary Value Analysis (BVA)
* **Principle:** Defects frequently occur at extreme boundary values of input parameters rather than within standard operating ranges.
* **Implementation:** For integer parameters with defined constraints (e.g. `18 <= Age <= 120`), APISentinel synthesizes targeted test vectors:
  * Lower Boundary: `Min` (18), `Min - 1` (17 - Negative validation)
  * Upper Boundary: `Max` (120), `Max + 1` (121 - Negative validation)

### 1.2 Equivalence Partitioning (EP)
* Input data domains are classified into valid and invalid partitions:
  * **Valid Partition:** Compliant email patterns (`alex@example.com`), valid alphanumeric strings within character limits.
  * **Invalid Partition:** Missing required fields, type mismatches (string in place of integer), malformed email regex patterns.

### 1.3 Security Fuzzing & Injection Defense
* Automated injection of SQL syntax (`admin' OR 1=1--`) and cross-site scripting tags (`<script>alert(1)</script>`) into input fields to verify that backend services return standardized `400 / 422` client error responses rather than unhandled `500 Internal Server Errors`.

---

## 2. Non-Functional Testing: Response Latency SLA

* **Latency Capture:** High-resolution monotonic timers (`time.perf_counter()`) record round-trip execution latency for every HTTP transaction.
* **SLA Thresholds:**
  * `< 300 ms`: Optimal Performance (Green)
  * `300 - 800 ms`: Warning Threshold (Yellow)
  * `> 800 ms` or `Timeout (5s)`: SLA Breach (Red)

---

## 3. Automated Regression & CI/CD Pipeline Architecture

APISentinel provides a headless CLI interface (`cli.py`) engineered for integration into continuous integration workflows:
* **Gating Policy:** Returns exit code `0` on successful suite execution and exit code `1` upon assertion or SLA failures.
* **Reporting:** Produces standalone self-contained HTML test artifacts suitable for CI build archive storage.
