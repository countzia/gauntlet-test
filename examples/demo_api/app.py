"""Demo catalog API with a spec-compliant mode and a drifting mode."""

from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

CATEGORIES = {"books", "tools", "electronics"}

SEED_ITEMS: dict[int, dict[str, Any]] = {
    1: {"id": 1, "name": "Notebook", "price": 12.5, "category": "books"},
    2: {"id": 2, "name": "Hammer", "price": 18.0, "category": "tools"},
    3: {"id": 3, "name": "Headphones", "price": 79.0, "category": "electronics"},
}
ITEMS: dict[int, dict[str, Any]] = {}
NEXT_ID = 4


def reset_state() -> None:
    global NEXT_ID
    ITEMS.clear()
    ITEMS.update({item_id: dict(item) for item_id, item in SEED_ITEMS.items()})
    NEXT_ID = 4


reset_state()


def create_app(mode: str | None = None) -> FastAPI:
    resolved = (mode or os.environ.get("GAUNTLET_DEMO_MODE") or "compliant").strip().lower()
    if resolved not in {"compliant", "violating"}:
        raise ValueError("mode must be 'compliant' or 'violating'")
    violate = resolved == "violating"

    app = FastAPI(title="Gauntlet Demo Items API", version="1.0.0")
    app.state.mode = resolved

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": "1.0.0"}

    @app.get("/items")
    def list_items(request: Request) -> JSONResponse:
        limit_raw = request.query_params.get("limit")
        category = request.query_params.get("category")
        limit = 10

        if limit_raw is not None:
            parsed_limit = _parse_int(limit_raw)
            if parsed_limit is None or parsed_limit < 1 or parsed_limit > 100:
                if not violate:
                    return _error(400, "invalid_limit", "limit must be an integer from 1 to 100")
            elif parsed_limit is not None:
                limit = parsed_limit

        if category is not None and category not in CATEGORIES and not violate:
            return _error(400, "invalid_category", "category is not in the documented enum")

        items = list(ITEMS.values())
        if category in CATEGORIES:
            items = [item for item in items if item["category"] == category]
        page = items[:limit]
        payload: dict[str, Any] = {"items": page, "total": len(items)}
        if violate:
            # Drift: drop a required response field.
            payload.pop("total")
        return JSONResponse(payload)

    @app.post("/items")
    async def create_item(request: Request) -> JSONResponse:
        global NEXT_ID
        try:
            body = await request.json()
        except Exception:
            body = None

        if violate:
            # Drift: accept invalid bodies and still claim 201.
            if not isinstance(body, dict):
                body = {}
            item = {
                "id": NEXT_ID,
                "name": str(body.get("name") or "untitled"),
                "price": body.get("price") if isinstance(body.get("price"), (int, float)) else 0,
                "category": body.get("category") if body.get("category") in CATEGORIES else "books",
            }
            ITEMS[NEXT_ID] = item
            NEXT_ID += 1
            return JSONResponse(item, status_code=201)

        problem = _validate_new_item(body)
        if problem:
            return _error(422, "validation_error", problem)

        assert isinstance(body, dict)
        item = {
            "id": NEXT_ID,
            "name": body["name"],
            "price": float(body["price"]),
            "category": body["category"],
        }
        ITEMS[NEXT_ID] = item
        NEXT_ID += 1
        return JSONResponse(item, status_code=201)

    @app.get("/items/{item_id}")
    def get_item(item_id: str) -> JSONResponse:
        parsed = _parse_int(item_id)
        if parsed is None or parsed < 1:
            if not violate:
                return _error(422, "validation_error", "item_id must be a positive integer")
            parsed = 1

        item = ITEMS.get(parsed)
        if item is None:
            return _error(404, "not_found", f"item {parsed} does not exist")

        payload = dict(item)
        if violate:
            # Drift: price is documented as a number, not a string.
            payload["price"] = str(payload["price"])
        return JSONResponse(payload)

    return app


def _validate_new_item(body: Any) -> str | None:
    if not isinstance(body, dict):
        return "body must be a JSON object"
    for field in ("name", "price", "category"):
        if field not in body:
            return f"missing required field '{field}'"
    extra = set(body) - {"name", "price", "category", "note"}
    if extra:
        return f"unexpected fields: {', '.join(sorted(extra))}"
    name = body["name"]
    if not isinstance(name, str):
        return "name must be a string"
    if len(name) < 1 or len(name) > 64:
        return "name must be between 1 and 64 characters"
    price = body["price"]
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        return "price must be a number"
    if price < 0:
        return "price must be >= 0"
    category = body["category"]
    if category not in CATEGORIES:
        return "category is not in the documented enum"
    note = body.get("note")
    if note is not None and (not isinstance(note, str) or len(note) > 200):
        return "note must be a string of at most 200 characters"
    return None


def _parse_int(value: str) -> int | None:
    try:
        if value.strip() != value or value == "":
            return None
        return int(value)
    except ValueError:
        return None


def _error(status: int, error: str, message: str) -> JSONResponse:
    return JSONResponse({"error": error, "message": message}, status_code=status)


app = create_app()
