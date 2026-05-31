"""Auth-related API endpoints."""

from fastapi import APIRouter, Depends

from app.core.auth import User, get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def get_me(user: User = Depends(get_current_user)):
    """Return the current authenticated user's info."""
    return {
        "id": str(user.id),
        "role": user.role,
        "email": user.email,
    }
