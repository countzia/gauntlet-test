"""Run the demo API: python -m examples.demo_api --mode compliant"""

from __future__ import annotations

import argparse

import uvicorn

from examples.demo_api.app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Gauntlet demo Items API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--mode", choices=("compliant", "violating"), default="compliant")
    args = parser.parse_args()
    uvicorn.run(create_app(args.mode), host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
