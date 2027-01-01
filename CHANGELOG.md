# Changelog

All notable changes to Gauntlet are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2027-01-01

### Added

- OpenAPI 3.x loader for JSON and YAML, with local `$ref` resolution
- Deterministic happy-path, boundary, and negative case generation
- Live HTTP runner with exact documented status checks and JSON Schema response validation
- Terminal, JSON, JUnit XML, and Markdown reports
- Optional latency SLA that can fail the run
- Demo Items API with compliant and violating modes
- GitHub Actions workflow for lint, types, and tests
