"""Project management API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import User, get_current_user
from app.core.database import get_session

router = APIRouter(prefix="/projects", tags=["projects"])


class CreateProjectRequest(BaseModel):
    """Request to create a project."""

    org_name: str
    org_slug: str
    project_name: str
    project_slug: str


class ProjectResponse(BaseModel):
    """Project response."""

    id: str
    name: str
    slug: str
    org_id: str
    created_at: str


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    req: CreateProjectRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Create a new organization and project, then add the user as owner.

    This uses service_role-level SQL to create the org, project, and membership,
    since the RLS policies require existing membership to create projects.
    """
    # Create organization
    result = await session.execute(
        text(
            """
            INSERT INTO public.organizations (name, slug)
            VALUES (:name, :slug)
            RETURNING id, name, slug, created_at
            """
        ),
        {"name": req.org_name, "slug": req.org_slug},
    )
    org = result.first()
    if not org:
        raise HTTPException(status_code=500, detail="Failed to create organization")

    # Create project
    result = await session.execute(
        text(
            """
            INSERT INTO public.projects (org_id, name, slug)
            VALUES (:org_id, :name, :slug)
            RETURNING id, name, slug, org_id, created_at
            """
        ),
        {"org_id": str(org.id), "name": req.project_name, "slug": req.project_slug},
    )
    project = result.first()
    if not project:
        raise HTTPException(status_code=500, detail="Failed to create project")

    # Add user as owner
    await session.execute(
        text(
            """
            INSERT INTO public.project_members (project_id, user_id, role)
            VALUES (:project_id, :user_id, 'owner')
            """
        ),
        {"project_id": str(project.id), "user_id": str(user.id)},
    )

    await session.commit()

    return {
        "id": str(project.id),
        "name": project.name,
        "slug": project.slug,
        "org_id": str(project.org_id),
        "created_at": project.created_at.isoformat(),
    }


@router.get("")
async def list_projects(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all projects the current user is a member of."""
    result = await session.execute(
        text(
            """
            SELECT p.id, p.name, p.slug, p.org_id, p.created_at
            FROM public.projects p
            JOIN public.project_members pm ON pm.project_id = p.id
            WHERE pm.user_id = :user_id
            ORDER BY p.created_at DESC
            """
        ),
        {"user_id": str(user.id)},
    )
    rows = result.all()
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "slug": r.slug,
            "org_id": str(r.org_id),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/{project_id}")
async def get_project(
    project_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get a single project by ID."""
    result = await session.execute(
        text(
            """
            SELECT p.id, p.name, p.slug, p.org_id, p.created_at
            FROM public.projects p
            JOIN public.project_members pm ON pm.project_id = p.id
            WHERE p.id = :project_id AND pm.user_id = :user_id
            """
        ),
        {"project_id": str(project_id), "user_id": str(user.id)},
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")

    return {
        "id": str(row.id),
        "name": row.name,
        "slug": row.slug,
        "org_id": str(row.org_id),
        "created_at": row.created_at.isoformat(),
    }
