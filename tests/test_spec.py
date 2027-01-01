"""OpenAPI loading: real specs work, legacy custom files fail loudly."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gauntlet.errors import SpecError
from gauntlet.spec import load_spec, resolve_refs


def test_loads_yaml_openapi_and_resolves_refs(fixture_spec: Path) -> None:
    spec = load_spec(fixture_spec)
    assert spec.title == "Fixture Catalog"
    assert spec.openapi_version.startswith("3.")
    operation_ids = {operation.operation_id for operation in spec.operations}
    assert operation_ids == {"getWidget", "createWidget"}

    get_widget = next(op for op in spec.operations if op.operation_id == "getWidget")
    assert get_widget.parameters[0].name == "widget_id"
    assert get_widget.parameters[0].schema["minimum"] == 1

    create = next(op for op in spec.operations if op.operation_id == "createWidget")
    assert create.request_body is not None
    schema = create.request_body.content["application/json"].schema
    assert schema is not None
    assert schema["properties"]["sku"]["enum"] == ["alpha", "beta"]


def test_loads_json_openapi(tmp_path: Path, fixture_spec: Path) -> None:
    import yaml

    document = yaml.safe_load(fixture_spec.read_text(encoding="utf-8"))
    json_path = tmp_path / "catalog.json"
    json_path.write_text(json.dumps(document), encoding="utf-8")
    spec = load_spec(json_path)
    assert len(spec.operations) == 2


def test_demo_spec_is_real_openapi(demo_spec: Path) -> None:
    spec = load_spec(demo_spec)
    assert len(spec.operations) >= 4
    assert all(operation.responses for operation in spec.operations)


def test_legacy_custom_format_is_rejected() -> None:
    path = Path(__file__).resolve().parent / "fixtures" / "legacy_endpoints.json"
    with pytest.raises(SpecError, match="custom endpoints format"):
        load_spec(path)


def test_swagger_2_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "swagger.json"
    path.write_text(json.dumps({"swagger": "2.0", "paths": {}}), encoding="utf-8")
    with pytest.raises(SpecError, match="OpenAPI 3.x"):
        load_spec(path)


def test_missing_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(SpecError, match="not found"):
        load_spec(tmp_path / "missing.yaml")


def test_unresolvable_ref_is_rejected() -> None:
    document = {"openapi": "3.0.3", "paths": {}, "components": {}}
    with pytest.raises(SpecError, match="Unresolvable"):
        resolve_refs({"$ref": "#/components/schemas/Missing"}, document)


def test_circular_ref_does_not_crash() -> None:
    document = {
        "components": {
            "schemas": {
                "Node": {
                    "type": "object",
                    "properties": {"child": {"$ref": "#/components/schemas/Node"}},
                }
            }
        }
    }
    resolved = resolve_refs(document["components"]["schemas"]["Node"], document)
    assert resolved["type"] == "object"
    assert resolved["properties"]["child"]["type"] == "object"
