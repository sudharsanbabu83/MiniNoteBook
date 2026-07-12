import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Notebook, Source, User


async def get_user_notebook(
    db: AsyncSession, notebook_id: uuid.UUID, user: User
) -> Notebook:
    result = await db.execute(
        select(Notebook).where(Notebook.id == notebook_id, Notebook.user_id == user.id)
    )
    notebook = result.scalar_one_or_none()
    if not notebook:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notebook not found")
    return notebook


async def check_source_limits(db: AsyncSession, notebook_id: uuid.UUID) -> None:
    count_result = await db.execute(
        select(func.count()).select_from(Source).where(Source.notebook_id == notebook_id)
    )
    count = count_result.scalar() or 0
    if count >= settings.max_sources_per_notebook:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {settings.max_sources_per_notebook} sources per notebook",
        )

    words_result = await db.execute(
        select(func.coalesce(func.sum(Source.word_count), 0)).where(Source.notebook_id == notebook_id)
    )
    total_words = words_result.scalar() or 0
    if total_words >= settings.max_words_per_notebook:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {settings.max_words_per_notebook} words per notebook reached",
        )
