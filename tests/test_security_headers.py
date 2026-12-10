"""Tests for the HTTP security headers (KAN-60)."""

import pytest
from fastapi.testclient import TestClient

from app.security_headers import API_CSP, SECURITY_HEADERS


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("get", "/health", 200),
        ("get", "/api/v1/facilities", 200),
        ("get", "/api/v1/users/me", 401),
        ("get", "/api/v1/facilities/999999", 404),
        ("post", "/api/v1/auth/login", 400),
    ],
)
def test_api_responses_carry_security_headers(
    client: TestClient, method: str, path: str, status: int
) -> None:
    """Successful and error responses all get the headers."""
    response = client.request(method, path, json={})
    assert response.status_code == status
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value
    assert response.headers["Content-Security-Policy"] == API_CSP


def test_docs_still_load_with_their_own_policy(client: TestClient) -> None:
    """Swagger UI keeps working: its CDN is allowed only on /docs."""
    response = client.get("/docs")
    assert response.status_code == 200
    csp = response.headers["Content-Security-Policy"]
    assert "https://cdn.jsdelivr.net" in csp
    assert "frame-ancestors 'none'" in csp
    assert response.headers["X-Frame-Options"] == "DENY"


def test_cors_preflight_keeps_working(client: TestClient) -> None:
    """The headers do not break CORS for the frontend origin."""
    response = client.options(
        "/api/v1/facilities",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert (
        response.headers["Access-Control-Allow-Origin"]
        == "http://localhost:5173"
    )
