import uuid
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_source_limits, get_user_notebook
from app.core.auth import get_current_user
from app.core.config import settings
from app.core.db import get_db
from app.models import Source, User
from app.schemas.notebook import SourceContentOut, SourceOut, SourceUpdate, TextSourceCreate, UrlSourceCreate
from app.services.ingestion.url_guard import validate_url
from app.services.storage import enqueue_ingestion, storage_service

router = APIRouter(prefix="/api/notebooks/{notebook_id}/sources", tags=["sources"])

ALLOWED_TYPES = {
    "application/pdf": "pdf",
    "text/plain": "text",
    "text/markdown": "markdown",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
}

EXT_TYPES = {".pdf": "pdf", ".txt": "text", ".md": "markdown", ".docx": "docx"}

CONTENT_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text": "text/plain",
    "markdown": "text/markdown",
}


@router.get("", response_model=list[SourceOut])
async def list_sources(
    notebook_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Source).where(Source.notebook_id == notebook_id).order_by(Source.created_at.desc())
    )
    return list(result.scalars().all())


@router.post("/upload", response_model=SourceOut, status_code=201)
async def upload_source(
    notebook_id: uuid.UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    await check_source_limits(db, notebook_id)

    content = await file.read()
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail=f"File exceeds {settings.max_file_size_mb}MB limit")

    content_type = file.content_type or ""
    filename = file.filename or "upload"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    source_type = ALLOWED_TYPES.get(content_type) or EXT_TYPES.get(ext)
    if not source_type:
        raise HTTPException(status_code=400, detail="Unsupported file type")

    storage_key = f"{notebook_id}/{uuid.uuid4()}/{filename}"
    storage_service.upload_bytes(storage_key, content, content_type or "application/octet-stream")

    source = Source(
        notebook_id=notebook_id,
        type=source_type,
        title=filename,
        storage_key=storage_key,
        status="pending",
        metadata_json={"filename": filename, "content_type": content_type},
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    enqueue_ingestion(source.id)
    return source


@router.post("/url", response_model=SourceOut, status_code=201)
async def add_url_source(
    notebook_id: uuid.UUID,
    data: UrlSourceCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    await check_source_limits(db, notebook_id)

    try:
        url = validate_url(data.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    source = Source(
        notebook_id=notebook_id,
        type="url",
        title=url,
        status="pending",
        metadata_json={"url": url},
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    enqueue_ingestion(source.id)
    return source


@router.post("/text", response_model=SourceOut, status_code=201)
async def add_text_source(
    notebook_id: uuid.UUID,
    data: TextSourceCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    await check_source_limits(db, notebook_id)

    source_type = "markdown" if data.title.endswith(".md") else "text"
    source = Source(
        notebook_id=notebook_id,
        type=source_type,
        title=data.title,
        parsed_text=data.content,
        status="pending",
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    enqueue_ingestion(source.id)
    return source


@router.patch("/{source_id}", response_model=SourceOut)
async def update_source(
    notebook_id: uuid.UUID,
    source_id: uuid.UUID,
    data: SourceUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Source).where(Source.id == source_id, Source.notebook_id == notebook_id)
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    if data.enabled is not None:
        source.enabled = data.enabled
    if data.title is not None:
        source.title = data.title
    await db.commit()
    await db.refresh(source)
    return source


@router.get("/{source_id}/content", response_model=SourceContentOut)
async def get_source_content(
    notebook_id: uuid.UUID,
    source_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Source).where(Source.id == source_id, Source.notebook_id == notebook_id)
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    return SourceContentOut(
        id=source.id,
        title=source.title,
        type=source.type,
        parsed_text=source.parsed_text,
        metadata_json=source.metadata_json,
    )


@router.get("/{source_id}/file")
async def get_source_file_url(
    notebook_id: uuid.UUID,
    source_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Source).where(Source.id == source_id, Source.notebook_id == notebook_id)
    )
    source = result.scalar_one_or_none()
    if not source or not source.storage_key:
        raise HTTPException(status_code=404, detail="File not found")
    # Return backend proxy URL — presigned MinIO URLs use internal Docker hostnames.
    return {"url": f"/api/notebooks/{notebook_id}/sources/{source_id}/file/download"}


@router.get("/{source_id}/file/download")
async def download_source_file(
    notebook_id: uuid.UUID,
    source_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Source).where(Source.id == source_id, Source.notebook_id == notebook_id)
    )
    source = result.scalar_one_or_none()
    if not source or not source.storage_key:
        raise HTTPException(status_code=404, detail="File not found")

    data = storage_service.download_bytes(source.storage_key)
    media_type = CONTENT_TYPES.get(source.type, "application/octet-stream")
    return StreamingResponse(
        BytesIO(data),
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{source.title}"'},
    )


@router.delete("/{source_id}", status_code=204)
async def delete_source(
    notebook_id: uuid.UUID,
    source_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Source).where(Source.id == source_id, Source.notebook_id == notebook_id)
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    if source.storage_key:
        try:
            storage_service.delete_object(source.storage_key)
        except Exception:
            pass
    await db.delete(source)
    await db.commit()


@router.post("/{source_id}/retry", response_model=SourceOut)
async def retry_source(
    notebook_id: uuid.UUID,
    source_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Source).where(Source.id == source_id, Source.notebook_id == notebook_id)
    )
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    source.status = "pending"
    await db.commit()
    await db.refresh(source)
    enqueue_ingestion(source.id)
    return source
