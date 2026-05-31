"""Shared test fixtures."""

import jwt
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings


@pytest.fixture
def mock_user_id():
    """A fixed UUID for test users."""
    return "d0d7896a-1fe1-4e32-9c5a-5eb1a37e3f44"


@pytest.fixture
def mock_jwt_token(mock_user_id):
    """Generate a valid JWT token for testing."""
    payload = {
        "sub": mock_user_id,
        "role": "authenticated",
        "email": "test@example.com",
        "aud": "authenticated",
        "iss": "supabase",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


@pytest.fixture
def auth_headers(mock_jwt_token):
    """Authorization headers with a valid JWT."""
    return {"Authorization": f"Bearer {mock_jwt_token}"}


@pytest.fixture
async def client():
    """Async HTTP client for testing (no auth)."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_client(auth_headers):
    """Async HTTP client with auth headers."""
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=auth_headers) as ac:
        yield ac
