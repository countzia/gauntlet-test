"""
Mock REST API Server for APISentinel Testing
Provides real HTTP endpoints with validation rules for automated QA test suites.
"""

from fastapi import FastAPI, Response, status, Query, Body, HTTPException
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict, Any
import uvicorn
import re

app = FastAPI(
    title="APISentinel Mock Services",
    description="Simulated Target Backend for API Test Automation & QA Scenarios",
    version="1.0.0"
)

# --- Models ---
class LoginRequest(BaseModel):
    username: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    age: int
    password: str

class OrderRequest(BaseModel):
    product_id: int
    quantity: int
    customer_id: str


# --- Health & Root ---
@app.get("/health")
def health_check():
    return {"status": "HEALTHY", "service": "APISentinel-Mock-Server", "version": "1.0.0"}


# --- Auth Endpoints ---
@app.post("/api/v1/auth/login")
def login_endpoint(payload: Dict[str, Any], response: Response):
    username = payload.get("username")
    password = payload.get("password")

    if not username or not password:
        response.status_code = status.HTTP_400_BAD_REQUEST
        return {"error": "ValidationError", "message": "Missing required fields 'username' or 'password'"}

    # SQL Injection / Malicious payload detection
    for val in [str(username), str(password)]:
        if "'" in val or "--" in val or "OR 1=1" in val.upper() or "<script" in val.lower():
            response.status_code = status.HTTP_400_BAD_REQUEST
            return {"error": "SecurityException", "message": "Illegal characters detected in input"}

    # Credential validation
    if username == "testuser" and password == "Secur3P@ssw0rd!":
        return {
            "status": "success",
            "token": "jwt_mock_token_eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
            "user": {"id": 1, "username": "testuser", "role": "tester"}
        }

    response.status_code = status.HTTP_401_UNAUTHORIZED
    return {"error": "Unauthorized", "message": "Invalid username or password"}


@app.post("/api/v1/auth/register")
def register_endpoint(payload: Dict[str, Any], response: Response):
    email = payload.get("email")
    age = payload.get("age")
    password = payload.get("password")

    # Missing field checks
    if email is None or age is None or password is None:
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        return {"error": "ValidationError", "message": "Required fields: email, age, password"}

    # Security check on password & email
    for val in [str(email), str(password)]:
        if "'" in val or "--" in val or "OR 1=1" in val.upper() or "<script" in val.lower():
            response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
            return {"error": "SecurityException", "message": "Unsafe payload detected in input field"}

    # Email regex check
    email_regex = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    if not isinstance(email, str) or not re.match(email_regex, email):
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        return {"error": "InvalidEmailFormat", "message": "Email format is invalid"}

    # Age boundary validation (18 - 120)
    if not isinstance(age, int) or age < 18 or age > 120:
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        return {"error": "BoundaryError", "message": f"Age must be between 18 and 120. Got: {age}"}

    # Password length check
    if not isinstance(password, str) or len(password) < 8:
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        return {"error": "WeakPassword", "message": "Password must be at least 8 characters long"}

    response.status_code = status.HTTP_201_CREATED
    return {
        "status": "created",
        "message": "User registered successfully",
        "user_id": 9942,
        "email": email
    }


# --- Shop Endpoints ---
@app.get("/api/v1/shop/products")
def get_products(
    limit: Optional[int] = Query(10, description="Items per page"),
    category: Optional[str] = Query(None, description="Category filter"),
    response: Response = None
):
    if category:
        if "'" in str(category) or "--" in str(category) or "<script" in str(category).lower():
            response.status_code = status.HTTP_400_BAD_REQUEST
            return {"error": "SecurityException", "message": "Invalid characters in category parameter"}

    if limit is not None and (limit < 1 or limit > 100):
        response.status_code = status.HTTP_400_BAD_REQUEST
        return {"error": "InvalidLimit", "message": "Limit must be an integer between 1 and 100"}

    mock_items = [
        {"id": 101, "name": "Security Key YubiKey 5", "price": 55.0, "category": "security", "in_stock": 140},
        {"id": 102, "name": "Mechanical Keyboard RGB", "price": 120.0, "category": "electronics", "in_stock": 45},
        {"id": 103, "name": "USB-C Hardware Sniffer", "price": 89.0, "category": "hardware", "in_stock": 12}
    ]

    if category:
        mock_items = [item for item in mock_items if item["category"].lower() == category.lower()]

    return {
        "total": len(mock_items),
        "limit": limit,
        "items": mock_items[:limit]
    }


@app.post("/api/v1/shop/orders")
def create_order(payload: Dict[str, Any], response: Response):
    product_id = payload.get("product_id")
    quantity = payload.get("quantity")
    customer_id = payload.get("customer_id")

    if product_id is None or quantity is None or customer_id is None:
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        return {"error": "ValidationError", "message": "Missing order specifications"}

    # Security check
    if "'" in str(customer_id) or "--" in str(customer_id) or "<script" in str(customer_id).lower():
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        return {"error": "SecurityException", "message": "Invalid characters in customer_id"}

    # Boundary check for product_id
    if not isinstance(product_id, int) or product_id < 1:
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        return {"error": "InvalidProductId", "message": "Product ID must be a positive integer"}

    # Quantity boundaries (1 to 50)
    if not isinstance(quantity, int) or quantity < 1 or quantity > 50:
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        return {"error": "InvalidQuantity", "message": f"Order quantity must be between 1 and 50 units. Got: {quantity}"}

    response.status_code = status.HTTP_201_CREATED
    return {
        "order_id": "ORD-2026-8819",
        "status": "CONFIRMED",
        "product_id": product_id,
        "quantity": quantity,
        "customer_id": customer_id,
        "total_amount": quantity * 55.0
    }


def start_mock_server(port: int = 8000):
    """Entrypoint to run uvicorn server"""
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    print("[*] Starting APISentinel Mock Target Server on http://127.0.0.1:8000")
    start_mock_server(8000)
