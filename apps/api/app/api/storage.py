"""File storage API endpoints."""

import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import User, get_current_user
from app.core.database import get_session

router = APIRouter(prefix="/storage", tags=["storage"])

UPLOAD_DIR = Path("/app/uploads")


@router.post("/upload")
async def upload_file(
    file: UploadFile,
    bucket: str = "default",
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Upload a file to a storage bucket."""
    # Get or verify bucket exists
    result = await session.execute(
        text("SELECT id, file_size_limit FROM storage.buckets WHERE name = :name"),
        {"name": bucket},
    )
    bucket_row = result.first()
    if not bucket_row:
        raise HTTPException(status_code=404, detail=f"Bucket '{bucket}' not found")

    # Read file content
    content = await file.read()
    file_size = len(content)

    # Check file size limit
    if bucket_row.file_size_limit and file_size > bucket_row.file_size_limit:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds size limit of {bucket_row.file_size_limit} bytes",
        )

    # Determine MIME type
    mime_type = file.content_type or mimetypes.guess_type(file.filename or "file")[0]

    # Create bucket directory
    bucket_dir = UPLOAD_DIR / bucket
    bucket_dir.mkdir(parents=True, exist_ok=True)

    # Write file to disk
    file_path = bucket_dir / (file.filename or "unnamed")
    file_path.write_bytes(content)

    # Record in database
    result = await session.execute(
        text(
            """
            INSERT INTO storage.objects (bucket_id, name, owner, size, mime_type)
            VALUES (:bucket_id, :name, :owner, :size, :mime_type)
            RETURNING id, name, size, mime_type, created_at
            """
        ),
        {
            "bucket_id": str(bucket_row.id),
            "name": file.filename or "unnamed",
            "owner": str(user.id),
            "size": file_size,
            "mime_type": mime_type,
        },
    )
    obj = result.first()
    await session.commit()

    return {
        "id": str(obj.id),
        "name": obj.name,
        "size": obj.size,
        "mime_type": obj.mime_type,
        "bucket": bucket,
        "created_at": obj.created_at.isoformat(),
    }


@router.get("/buckets")
async def list_buckets(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all storage buckets."""
    result = await session.execute(
        text("SELECT id, name, public, created_at FROM storage.buckets ORDER BY name")
    )
    rows = result.all()
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "public": r.public,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/objects/{bucket}")
async def list_objects(
    bucket: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """List all objects in a bucket."""
    result = await session.execute(
        text(
            """
            SELECT o.id, o.name, o.size, o.mime_type, o.owner, o.created_at
            FROM storage.objects o
            JOIN storage.buckets b ON b.id = o.bucket_id
            WHERE b.name = :bucket
            ORDER BY o.created_at DESC
            """
        ),
        {"bucket": bucket},
    )
    rows = result.all()
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "size": r.size,
            "mime_type": r.mime_type,
            "owner": str(r.owner) if r.owner else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
