"""JWT authentication utilities."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Header, HTTPException, status

from app.core.config import settings


@dataclass
class User:
    """Authenticated user from JWT."""

    id: UUID
    role: str
    email: str | None = None


def decode_token(token: str) -> dict:
    """Decode and verify a JWT token."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    """Extract the current user from the Authorization header.

    Expects: Bearer <jwt_token>
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )

    token = authorization.removeprefix("Bearer ").strip()
    payload = decode_token(token)

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing 'sub' claim",
        )

    return User(
        id=UUID(sub),
        role=payload.get("role", "authenticated"),
        email=payload.get("email"),
    )


async def get_service_role_user() -> User:
    """Return a service-role user (bypasses RLS). Used for admin operations."""
    return User(
        id=UUID("00000000-0000-0000-0000-000000000000"),
        role="service_role",
    )
