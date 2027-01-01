"""Typed structures shared by the loader, generator, runner, and reporters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

CaseKind = Literal["happy", "negative", "boundary"]
JsonValue = Any


@dataclass(frozen=True)
class Parameter:
    name: str
    location: str
    required: bool
    schema: dict[str, Any]
    example: JsonValue | None = None
    description: str = ""


@dataclass(frozen=True)
class MediaType:
    content_type: str
    schema: dict[str, Any] | None
    example: JsonValue | None = None


@dataclass(frozen=True)
class ResponseSpec:
    status: str
    description: str
    content: dict[str, MediaType] = field(default_factory=dict)


@dataclass(frozen=True)
class RequestBody:
    required: bool
    content: dict[str, MediaType]


@dataclass(frozen=True)
class Operation:
    method: str
    path: str
    operation_id: str
    summary: str
    parameters: tuple[Parameter, ...]
    request_body: RequestBody | None
    responses: dict[str, ResponseSpec]
    security_required: bool


@dataclass(frozen=True)
class ApiSpec:
    title: str
    version: str
    openapi_version: str
    servers: tuple[str, ...]
    operations: tuple[Operation, ...]
    source_path: str


@dataclass
class ContractCase:
    case_id: str
    operation_id: str
    method: str
    path_template: str
    kind: CaseKind
    title: str
    path_params: dict[str, JsonValue]
    query: dict[str, JsonValue]
    headers: dict[str, str]
    body: JsonValue | None
    content_type: str | None
    expected_statuses: tuple[int, ...]
    expect_success: bool
    mutation: str | None = None


@dataclass
class CaseResult:
    case: ContractCase
    passed: bool
    actual_status: int | None
    latency_ms: float
    failures: list[str]
    request_url: str
    response_headers: dict[str, str]
    response_body: JsonValue | None
    sla_breached: bool = False


@dataclass
class RunSummary:
    total: int
    passed: int
    failed: int
    sla_breaches: int
    duration_ms: float
    avg_latency_ms: float


@dataclass
class RunReport:
    tool: str
    version: str
    spec_path: str
    spec_title: str
    base_url: str
    summary: RunSummary
    results: list[CaseResult]
    sla_ms: int | None
    fail_on_sla: bool
