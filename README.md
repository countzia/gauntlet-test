# Gauntlet

Gauntlet is a command-line contract tester for HTTP APIs. It reads an OpenAPI 3.x document, generates a finite set of requests from the documented schemas, calls a live server, and reports where the implementation drifts from the spec.

Use it locally or in CI when you want a deterministic answer to: "does this API still match the contract we published?"

## What it checks

- **Happy-path requests** built from examples, defaults, and schema constraints
- **Negative and boundary requests** derived from `required`, `minimum` / `maximum`, `minLength` / `maxLength`, `enum`, `format`, and type
- **Exact status codes** documented for that operation. A case that expects `422` does not pass on `400` or `401`
- **Response bodies** validated against the JSON Schema for the returned status
- **Optional latency SLA**, which can fail the run when you pass `--fail-on-sla`

## What it does not do yet

- OpenAPI 2.0 / Swagger, GraphQL, or gRPC
- External `$ref` files or URLs (bundle the spec first)
- Property-based fuzzing, shrinking, or stateful operation links
- Automatic login flows. Pass credentials with `--header`
- Multipart uploads, callbacks, and webhooks
- Exhaustive `oneOf` / `anyOf` generation. The first concrete branch is used

If you need large-scale schema fuzzing, use [Schemathesis](https://schemathesis.readthedocs.io/). Gauntlet is the smaller tool: one deterministic matrix, readable case IDs, and CI reports.

## Install

Python 3.10 or newer:

```bash
git clone https://github.com/countzia/gauntlet-test.git
cd gauntlet-test
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

For the demo API and the project's own tests:

```bash
pip install -e ".[dev]"
```

## Quickstart

Start the demo API in one terminal:

```bash
python -m examples.demo_api --mode compliant
```

In another terminal, list the generated cases and run them:

```bash
gauntlet list --spec examples/demo_api/openapi.yaml
gauntlet run --spec examples/demo_api/openapi.yaml --base-url http://127.0.0.1:8000
```

The compliant demo should pass. Restart the demo in violating mode to see drift get caught:

```bash
python -m examples.demo_api --mode violating --port 8001
gauntlet run --spec examples/demo_api/openapi.yaml --base-url http://127.0.0.1:8001
```

## Example output

Compliant demo:

```text
gauntlet 0.1.0
spec: Gauntlet Demo Items API (examples/demo_api/openapi.yaml)
target: http://127.0.0.1:8000

  PASS  getHealth::happy  GET /health  -> 200  3.3ms
  PASS  createItem::missing-body-name  POST /items  -> 422  0.8ms
  PASS  getItem::happy  GET /items/{item_id}  -> 200  1.0ms

26/26 passed, 0 failed, 0 SLA breach(es), avg 1.0ms
```

Violating demo (excerpt):

```text
  FAIL  listItems::happy  GET /items  -> 200  2.0ms
        Happy path GET /items
        - response schema: <root>: 'total' is a required property
  FAIL  createItem::missing-body-name  POST /items  -> 201  0.7ms
        Missing required body field 'name'
        - expected status 422, got 201
  FAIL  getItem::happy  GET /items/{item_id}  -> 200  0.9ms
        Happy path GET /items/{item_id}
        - response schema: price: '12.5' is not of type 'number'

2/26 passed, 24 failed, 0 SLA breach(es), avg 0.9ms
```

## CLI

```text
gauntlet list --spec OPENAPI
gauntlet run --spec OPENAPI --base-url URL [options]
```

| Option | Purpose |
| --- | --- |
| `--header NAME:VALUE` | Extra request header. Repeatable. Put API keys here, not in the URL |
| `--timeout SECONDS` | Per-request timeout. Default `10` |
| `--sla-ms N` | Record a breach when a response is slower than `N` ms |
| `--fail-on-sla` | Treat SLA breaches as failures. Requires `--sla-ms` |
| `--skip-negative` | Run happy-path and valid boundary cases only |
| `--json PATH` | Write a JSON report |
| `--junit PATH` | Write JUnit XML for CI |
| `--markdown PATH` | Write a Markdown summary, suitable for a pull request comment |
| `--verbose` | Print every case title |

Exit codes:

| Code | Meaning |
| --- | --- |
| `0` | All cases passed |
| `1` | One or more contract failures, or SLA failures when `--fail-on-sla` is set |
| `2` | Usage error or invalid spec |
| `3` | Target API unreachable |

Happy-path cases need example values that exist on the target. Path parameters should include an `example` that the live API can serve.

## CI

This repository runs `ruff`, `mypy`, and `pytest` in GitHub Actions. A second workflow shows how another project can start its API and gate on `gauntlet run`. See [`.github/workflows/example-contract.yml`](.github/workflows/example-contract.yml).
 
## Docker

```bash
docker build -t gauntlet .
docker run --rm gauntlet --help
docker run --rm --network host \
  -v "$PWD/examples/demo_api/openapi.yaml:/spec/openapi.yaml:ro" \
  gauntlet run --spec /spec/openapi.yaml --base-url http://127.0.0.1:8000
```

The image runs as a non-root user.

## Comparison with Schemathesis

| | Gauntlet | Schemathesis |
| --- | --- | --- |
| Input | Local OpenAPI 3.x file | OpenAPI / GraphQL, files or URLs |
| Strategy | Finite deterministic cases from schema constraints | Property-based generation, coverage, and fuzzing |
| Status assertions | Exact codes documented for that case | Configurable conformance checks |
| Output | Terminal, JSON, JUnit XML, Markdown | CLI report, JUnit, and related tooling |
| Best fit | Small teams that want a readable CI gate | Broader robustness testing and bug hunting |

Gauntlet is not a replacement for Schemathesis. It is a smaller, example-driven contract check.

## Development

```bash
pip install -e ".[dev]"
ruff check src tests examples
mypy src/gauntlet
pytest
```

Design notes: [docs/architecture.md](docs/architecture.md)

## License

MIT. See [LICENSE](LICENSE).
