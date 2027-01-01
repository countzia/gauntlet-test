# Demo Items API

This example exists so Gauntlet can be tried against a live server.

```bash
# Spec-compliant behaviour
python -m examples.demo_api --mode compliant

# Deliberate contract drift
python -m examples.demo_api --mode violating --port 8001
```

The OpenAPI document is [`openapi.yaml`](openapi.yaml). Happy-path `GET /items/{item_id}` uses `item_id` example `1`, which the seed data provides.

Violating mode:

- accepts invalid `POST /items` bodies and still returns `201`
- omits the required `total` field from `GET /items`
- returns `price` as a string
- accepts invalid query and path parameters
