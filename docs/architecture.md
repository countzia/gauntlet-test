# Architecture

Gauntlet is a small pipeline: load a spec, generate cases, call the API, judge each response, write reports.

```text
OpenAPI 3.x file
    -> spec loader ($ref resolution, operation extraction)
    -> case generator (happy path, valid boundaries, negative mutations)
    -> HTTP runner
    -> response validator (status + JSON Schema)
    -> reporters (terminal, JSON, JUnit, Markdown)
```

## Why a finite matrix

Contract drift is easiest to act on when every failure has a stable name. `createItem::missing-body-name` means the same thing on a laptop and in CI. A deterministic matrix also keeps pull-request comments short enough to read.

The tradeoff is coverage. Gauntlet will not invent thousands of payloads or shrink a failing input. Specs that need that style of testing should use a property-based tool.

## Spec loading

The loader accepts JSON or YAML and requires an `openapi` field in the `3.x` range. Local `$ref` pointers are resolved before operations are extracted, including refs under `components.parameters`, `requestBodies`, `responses`, and `schemas`. Sibling keys next to `$ref` are merged. Cycles are broken with a generic object so a recursive schema cannot hang the loader.

External refs are rejected. Supporting them would require a file or HTTP resolver, cache policy, and a security review of remote documents. Bundling the spec first keeps 0.1.0 predictable.

OpenAPI 3.0 schemas are normalized before validation: `nullable` becomes a null type, and boolean `exclusiveMinimum` / `exclusiveMaximum` become numeric bounds.

## Case generation

Each operation produces:

1. One happy-path request from examples, defaults, enums, and generated values that satisfy the schema
2. Valid boundary requests for numeric path and query parameters (`minimum`, `maximum`)
3. Negative requests that change one thing at a time: missing required field, wrong type, value outside `enum`, invalid `format`, length or numeric bound violation

One mutation per case keeps failures diagnosable. If a request omitted two required fields, a 422 would not say which rule the server enforced.

Negative cases expect the validation statuses the spec actually documents. If the operation lists `400` or `422`, those are the only accepted codes. A documented `401` is not treated as a substitute for a validation error.

## Response validation

A case fails when:

- the status is not one of the expected documented codes
- the status is undocumented
- the body is not JSON when the spec documents a JSON response
- the body does not match the response schema, including required fields, types, and `additionalProperties`

Format checks are enabled during schema validation, so a documented `email` or `uuid` in a response is actually enforced.

## Authentication

Gauntlet does not implement OAuth or login sequences. Operations can still be tested by passing headers:

```bash
gauntlet run --spec openapi.yaml --base-url https://api.example.com \
  --header "Authorization: Bearer $TOKEN"
```

Secrets belong in headers or the environment, not in query strings.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Pass |
| 1 | Contract or gated SLA failure |
| 2 | Bad spec or CLI usage |
| 3 | Target unreachable |

CI can distinguish "the API drifted" from "the workflow is misconfigured."

## Demo API

`examples/demo_api` serves the same OpenAPI document in two modes. Compliant mode follows the spec. Violating mode accepts invalid writes, drops a required list field, and returns a numeric field as a string. The integration tests assert that the first mode passes and the second mode fails for those specific reasons.

## Current limits

The generator uses the first concrete branch of `oneOf` / `anyOf`, skips multipart bodies, and does not walk OpenAPI `links`. Those are deliberate 0.1.0 cuts, not hidden features.
