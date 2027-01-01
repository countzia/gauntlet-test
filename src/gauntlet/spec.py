"""Load OpenAPI 3.x documents and resolve local $ref pointers."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from gauntlet.errors import SpecError
from gauntlet.models import ApiSpec, MediaType, Operation, Parameter, RequestBody, ResponseSpec
from gauntlet.schema import coerce_example, normalize_schema

HTTP_METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
MAX_REF_DEPTH = 64


def load_spec(path: str | Path) -> ApiSpec:
    spec_path = Path(path)
    if not spec_path.is_file():
        raise SpecError(f"Spec file not found: {spec_path}")

    raw = _read_document(spec_path)
    if not isinstance(raw, dict):
        raise SpecError("OpenAPI document must be a mapping at the root")

    version = str(raw.get("openapi") or "")
    if not version.startswith("3."):
        swagger = raw.get("swagger")
        if swagger:
            raise SpecError(
                f"Swagger/OpenAPI {swagger} is not supported. Gauntlet reads OpenAPI 3.x only."
            )
        if "endpoints" in raw:
            raise SpecError(
                "This file looks like the old custom endpoints format. "
                "Gauntlet now requires a real OpenAPI 3.x document."
            )
        raise SpecError("Document is missing an OpenAPI 3.x 'openapi' field")

    resolved = resolve_refs(raw, raw)
    if not isinstance(resolved, dict):
        raise SpecError("Resolved OpenAPI document must be a mapping")

    operations = tuple(_extract_operations(resolved, version))
    if not operations:
        raise SpecError("OpenAPI document contains no HTTP operations under 'paths'")

    raw_info = resolved.get("info")
    info = raw_info if isinstance(raw_info, dict) else {}
    servers = _extract_servers(resolved)
    return ApiSpec(
        title=str(info.get("title") or spec_path.name),
        version=str(info.get("version") or "unknown"),
        openapi_version=version,
        servers=servers,
        operations=operations,
        source_path=str(spec_path),
    )


def _read_document(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    try:
        if suffix in {".yaml", ".yml"}:
            loaded = yaml.safe_load(text)
        elif suffix == ".json":
            loaded = json.loads(text)
        else:
            try:
                loaded = json.loads(text)
            except json.JSONDecodeError:
                loaded = yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise SpecError(f"Could not parse spec {path}: {exc}") from exc
    return _coerce_yaml_scalars(loaded)


def _coerce_yaml_scalars(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _coerce_yaml_scalars(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_coerce_yaml_scalars(item) for item in value]
    return coerce_example(value)


def resolve_refs(node: Any, root: dict[str, Any], stack: tuple[str, ...] = ()) -> Any:
    if isinstance(node, list):
        return [resolve_refs(item, root, stack) for item in node]
    if not isinstance(node, dict):
        return node

    ref = node.get("$ref")
    if isinstance(ref, str):
        if not ref.startswith("#/"):
            raise SpecError(
                f"Only local $ref pointers are supported in 0.1.0 (got {ref!r}). "
                "Bundle external files into the spec first."
            )
        if ref in stack:
            # Break cycles by leaving a generic object. Generation and
            # validation still work for the non-recursive parts of the schema.
            return {"type": "object", "description": f"circular reference {ref}"}
        if len(stack) >= MAX_REF_DEPTH:
            raise SpecError(f"$ref nesting exceeded {MAX_REF_DEPTH} at {ref}")
        target = _lookup_ref(root, ref)
        resolved_target = resolve_refs(deepcopy(target), root, stack + (ref,))
        siblings = {key: value for key, value in node.items() if key != "$ref"}
        if siblings and isinstance(resolved_target, dict):
            merged = dict(resolved_target)
            merged.update(resolve_refs(siblings, root, stack))
            return merged
        return resolved_target

    return {key: resolve_refs(value, root, stack) for key, value in node.items()}


def _lookup_ref(root: dict[str, Any], ref: str) -> Any:
    current: Any = root
    for raw_part in ref[2:].split("/"):
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and part in current:
            current = current[part]
            continue
        if isinstance(current, list):
            try:
                current = current[int(part)]
                continue
            except (ValueError, IndexError) as exc:
                raise SpecError(f"Unresolvable $ref {ref}") from exc
        raise SpecError(f"Unresolvable $ref {ref}")
    return current


def _extract_servers(document: dict[str, Any]) -> tuple[str, ...]:
    servers = document.get("servers") or []
    urls: list[str] = []
    if isinstance(servers, list):
        for server in servers:
            if isinstance(server, dict) and isinstance(server.get("url"), str):
                urls.append(server["url"])
    return tuple(urls)


def _extract_operations(document: dict[str, Any], openapi_version: str) -> list[Operation]:
    paths = document.get("paths")
    if not isinstance(paths, dict):
        raise SpecError("OpenAPI document is missing a 'paths' object")

    operations: list[Operation] = []
    for path, path_item in paths.items():
        if not isinstance(path, str) or not isinstance(path_item, dict):
            continue
        path_params = _parse_parameters(path_item.get("parameters"), openapi_version, path)
        for method in HTTP_METHODS:
            raw_op = path_item.get(method)
            if not isinstance(raw_op, dict):
                continue
            operations.append(
                _parse_operation(method, path, raw_op, path_params, document, openapi_version)
            )
    return operations


def _parse_operation(
    method: str,
    path: str,
    raw_op: dict[str, Any],
    path_params: list[Parameter],
    document: dict[str, Any],
    openapi_version: str,
) -> Operation:
    op_params = _parse_parameters(raw_op.get("parameters"), openapi_version, path)
    merged = _merge_parameters(path_params, op_params)
    operation_id = str(raw_op.get("operationId") or f"{method}_{path}")
    responses = _parse_responses(raw_op.get("responses"), openapi_version, operation_id)
    request_body = _parse_request_body(raw_op.get("requestBody"), openapi_version, operation_id)
    security_required = _security_required(raw_op, document)
    return Operation(
        method=method.upper(),
        path=path,
        operation_id=operation_id,
        summary=str(raw_op.get("summary") or raw_op.get("description") or ""),
        parameters=tuple(merged),
        request_body=request_body,
        responses=responses,
        security_required=security_required,
    )


def _merge_parameters(path_params: list[Parameter], op_params: list[Parameter]) -> list[Parameter]:
    merged: dict[tuple[str, str], Parameter] = {
        (param.location, param.name): param for param in path_params
    }
    for param in op_params:
        merged[(param.location, param.name)] = param
    return list(merged.values())


def _parse_parameters(raw: Any, openapi_version: str, path: str) -> list[Parameter]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise SpecError(f"parameters for {path} must be a list")
    parsed: list[Parameter] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        location = item.get("in")
        if not isinstance(name, str) or not isinstance(location, str):
            raise SpecError(f"parameter on {path} is missing name or in")
        schema = item.get("schema")
        if schema is None and "content" in item:
            content = item.get("content")
            if isinstance(content, dict) and content:
                first = next(iter(content.values()))
                if isinstance(first, dict):
                    schema = first.get("schema")
        schema_obj = schema if isinstance(schema, dict) else {"type": "string"}
        example = item.get("example")
        if example is None:
            example = schema_obj.get("example")
        parsed.append(
            Parameter(
                name=name,
                location=location,
                required=bool(item.get("required") or location == "path"),
                schema=normalize_schema(schema_obj, openapi_version),
                example=example,
                description=str(item.get("description") or ""),
            )
        )
    return parsed


def _parse_request_body(raw: Any, openapi_version: str, operation_id: str) -> RequestBody | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise SpecError(f"requestBody for {operation_id} must be an object")
    content = _parse_content(raw.get("content"), openapi_version, f"{operation_id} requestBody")
    return RequestBody(required=bool(raw.get("required")), content=content)


def _parse_responses(raw: Any, openapi_version: str, operation_id: str) -> dict[str, ResponseSpec]:
    if not isinstance(raw, dict) or not raw:
        raise SpecError(f"operation {operation_id} must document at least one response")
    parsed: dict[str, ResponseSpec] = {}
    for status, response in raw.items():
        if not isinstance(response, dict):
            continue
        parsed[str(status)] = ResponseSpec(
            status=str(status),
            description=str(response.get("description") or ""),
            content=_parse_content(
                response.get("content"), openapi_version, f"{operation_id} response {status}"
            ),
        )
    if not parsed:
        raise SpecError(f"operation {operation_id} has no usable responses")
    return parsed


def _parse_content(raw: Any, openapi_version: str, context: str) -> dict[str, MediaType]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise SpecError(f"{context} content must be an object")
    parsed: dict[str, MediaType] = {}
    for content_type, media in raw.items():
        if not isinstance(media, dict):
            continue
        schema = media.get("schema")
        example = media.get("example")
        if example is None and isinstance(media.get("examples"), dict):
            first_example = next(iter(media["examples"].values()), None)
            if isinstance(first_example, dict):
                example = first_example.get("value")
        parsed[str(content_type)] = MediaType(
            content_type=str(content_type),
            schema=normalize_schema(schema, openapi_version) if schema is not None else None,
            example=example,
        )
    return parsed


def _security_required(operation: dict[str, Any], document: dict[str, Any]) -> bool:
    security = operation.get("security") if "security" in operation else document.get("security")
    if not security:
        return False
    return not (isinstance(security, list) and any(item == {} for item in security))


def documented_status_codes(operation: Operation) -> list[int]:
    codes: list[int] = []
    for key in operation.responses:
        if key.isdigit():
            codes.append(int(key))
    return codes


def success_status_codes(operation: Operation) -> list[int]:
    return [code for code in documented_status_codes(operation) if 200 <= code < 300]


def client_error_status_codes(operation: Operation) -> list[int]:
    return [code for code in documented_status_codes(operation) if 400 <= code < 500]


def preferred_validation_statuses(operation: Operation) -> tuple[int, ...]:
    """Statuses the spec documents for invalid input.

    400 and 422 are treated as validation failures when present. Other 4xx
    codes such as 401 are not accepted as a substitute.
    """
    documented = client_error_status_codes(operation)
    preferred = [code for code in documented if code in {400, 422}]
    if preferred:
        return tuple(preferred)
    return tuple(documented)


def json_media(content: dict[str, MediaType]) -> MediaType | None:
    if "application/json" in content:
        return content["application/json"]
    for content_type, media in content.items():
        if content_type.endswith("+json") or content_type == "application/json":
            return media
    return None


def response_for_status(operation: Operation, status: int) -> ResponseSpec | None:
    exact = operation.responses.get(str(status))
    if exact is not None:
        return exact
    wildcard = f"{status // 100}XX"
    if wildcard in operation.responses:
        return operation.responses[wildcard]
    lowered = wildcard.lower()
    if lowered in operation.responses:
        return operation.responses[lowered]
    return operation.responses.get("default")
