import json
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_user_notebook
from app.core.auth import get_current_user
from app.core.config import settings
from app.core.db import get_db
from app.models import Note, Source, User
from app.schemas.notebook import NoteCreate, NoteOut, SuggestedQuestionsOut
from app.services.rag.query import generate_suggested_questions

router = APIRouter(prefix="/api/notebooks/{notebook_id}", tags=["notes"])


@router.post("/notes", response_model=NoteOut, status_code=201)
async def create_note(
    notebook_id: uuid.UUID,
    data: NoteCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    note = Note(
        notebook_id=notebook_id,
        content=data.content,
        source_message_id=data.source_message_id,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return note


@router.get("/notes", response_model=list[NoteOut])
async def list_notes(
    notebook_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Note).where(Note.notebook_id == notebook_id).order_by(Note.created_at.desc())
    )
    return list(result.scalars().all())


@router.get("/suggested-questions", response_model=SuggestedQuestionsOut)
async def suggested_questions(
    notebook_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)

    import redis

    r = redis.from_url(settings.redis_url)
    cache_key = f"suggested_questions:{notebook_id}"
    cached = r.get(cache_key)
    if cached:
        return SuggestedQuestionsOut(questions=json.loads(cached))

    result = await db.execute(
        select(Source).where(
            Source.notebook_id == notebook_id, Source.status == "ready", Source.enabled.is_(True)
        )
    )
    sources = list(result.scalars().all())
    questions = await generate_suggested_questions(sources)
    r.setex(cache_key, 3600, json.dumps(questions))
    return SuggestedQuestionsOut(questions=questions)
