import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_user_notebook
from app.core.auth import get_current_user
from app.core.db import get_db
from app.models import Chunk, Conversation, Message, Notebook, Source, User
from app.schemas.notebook import NotebookCreate, NotebookOut, NotebookUpdate

router = APIRouter(prefix="/api/notebooks", tags=["notebooks"])


async def notebook_to_out(db: AsyncSession, notebook: Notebook) -> NotebookOut:
    count_result = await db.execute(
        select(func.count()).select_from(Source).where(Source.notebook_id == notebook.id)
    )
    source_count = count_result.scalar() or 0
    return NotebookOut(
        id=notebook.id,
        title=notebook.title,
        description=notebook.description,
        icon=notebook.icon,
        source_count=source_count,
        created_at=notebook.created_at,
        updated_at=notebook.updated_at,
    )


@router.get("", response_model=list[NotebookOut])
async def list_notebooks(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Notebook).where(Notebook.user_id == user.id).order_by(Notebook.updated_at.desc())
    )
    notebooks = result.scalars().all()
    return [await notebook_to_out(db, n) for n in notebooks]


@router.post("", response_model=NotebookOut, status_code=201)
async def create_notebook(
    data: NotebookCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notebook = Notebook(user_id=user.id, title=data.title, description=data.description)
    db.add(notebook)
    await db.commit()
    await db.refresh(notebook)
    return await notebook_to_out(db, notebook)


@router.get("/{notebook_id}", response_model=NotebookOut)
async def get_notebook(
    notebook_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notebook = await get_user_notebook(db, notebook_id, user)
    return await notebook_to_out(db, notebook)


@router.patch("/{notebook_id}", response_model=NotebookOut)
async def update_notebook(
    notebook_id: uuid.UUID,
    data: NotebookUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notebook = await get_user_notebook(db, notebook_id, user)
    if data.title is not None:
        notebook.title = data.title
    if data.description is not None:
        notebook.description = data.description
    await db.commit()
    await db.refresh(notebook)
    return await notebook_to_out(db, notebook)


@router.delete("/{notebook_id}", status_code=204)
async def delete_notebook(
    notebook_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notebook = await get_user_notebook(db, notebook_id, user)
    await db.delete(notebook)
    await db.commit()


@router.post("/{notebook_id}/duplicate", response_model=NotebookOut, status_code=201)
async def duplicate_notebook(
    notebook_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    notebook = await get_user_notebook(db, notebook_id, user)
    new_notebook = Notebook(
        user_id=user.id,
        title=f"{notebook.title} (copy)",
        description=notebook.description,
        icon=notebook.icon,
    )
    db.add(new_notebook)
    await db.flush()

    sources_result = await db.execute(select(Source).where(Source.notebook_id == notebook.id))
    for source in sources_result.scalars().all():
        new_source = Source(
            notebook_id=new_notebook.id,
            type=source.type,
            title=source.title,
            storage_key=source.storage_key,
            parsed_text=source.parsed_text,
            word_count=source.word_count,
            token_count=source.token_count,
            status=source.status,
            metadata_json=source.metadata_json,
            enabled=source.enabled,
        )
        db.add(new_source)
        await db.flush()

        chunks_result = await db.execute(select(Chunk).where(Chunk.source_id == source.id))
        for chunk in chunks_result.scalars().all():
            db.add(
                Chunk(
                    source_id=new_source.id,
                    notebook_id=new_notebook.id,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    token_count=chunk.token_count,
                    page_number=chunk.page_number,
                    start_offset=chunk.start_offset,
                    end_offset=chunk.end_offset,
                    embedding=chunk.embedding,
                )
            )

    conv_result = await db.execute(
        select(Conversation).where(Conversation.notebook_id == notebook.id)
    )
    for conv in conv_result.scalars().all():
        new_conv = Conversation(notebook_id=new_notebook.id, title=conv.title)
        db.add(new_conv)
        await db.flush()
        msg_result = await db.execute(select(Message).where(Message.conversation_id == conv.id))
        for msg in msg_result.scalars().all():
            db.add(
                Message(
                    conversation_id=new_conv.id,
                    role=msg.role,
                    content=msg.content,
                    citations_json=msg.citations_json,
                    source_ids_used=msg.source_ids_used,
                )
            )

    await db.commit()
    await db.refresh(new_notebook)
    return await notebook_to_out(db, new_notebook)
