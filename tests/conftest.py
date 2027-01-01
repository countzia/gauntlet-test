"""Shared fixtures, including a live demo API server."""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from examples.demo_api.app import create_app, reset_state

ROOT = Path(__file__).resolve().parents[1]
DEMO_SPEC = ROOT / "examples" / "demo_api" / "openapi.yaml"
FIXTURE_SPEC = Path(__file__).resolve().parent / "fixtures" / "catalog.openapi.yaml"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class DemoServer:
    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.port = _free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._server = uvicorn.Server(
            uvicorn.Config(
                create_app(mode),
                host="127.0.0.1",
                port=self.port,
                log_level="error",
            )
        )
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def start(self) -> None:
        reset_state()
        self._thread.start()
        deadline = time.time() + 5
        while time.time() < deadline:
            if self._server.started:
                return
            time.sleep(0.05)
        raise RuntimeError(f"demo server ({self.mode}) failed to start")

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=5)


@pytest.fixture
def demo_spec() -> Path:
    return DEMO_SPEC


@pytest.fixture
def fixture_spec() -> Path:
    return FIXTURE_SPEC


@pytest.fixture
def compliant_server() -> Iterator[DemoServer]:
    server = DemoServer("compliant")
    server.start()
    try:
        yield server
    finally:
        server.stop()
        reset_state()


@pytest.fixture
def violating_server() -> Iterator[DemoServer]:
    server = DemoServer("violating")
    server.start()
    try:
        yield server
    finally:
        server.stop()
        reset_state()
