import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_user_notebook
from app.core.auth import get_current_user
from app.core.db import async_session, get_db
from app.models import Conversation, Message, User
from app.schemas.notebook import ChatRequest, ConversationCreate, ConversationOut, MessageOut
from app.services.rag.query import stream_chat_response

router = APIRouter(prefix="/api/notebooks/{notebook_id}", tags=["chat"])


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(
    notebook_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Conversation)
        .where(Conversation.notebook_id == notebook_id)
        .order_by(Conversation.updated_at.desc())
    )
    return list(result.scalars().all())


@router.post("/conversations", response_model=ConversationOut, status_code=201)
async def create_conversation(
    notebook_id: uuid.UUID,
    data: ConversationCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    conv = Conversation(notebook_id=notebook_id, title=data.title)
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
async def list_messages(
    notebook_id: uuid.UUID,
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    conv_result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.notebook_id == notebook_id
        )
    )
    if not conv_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Conversation not found")

    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
    )
    return list(result.scalars().all())


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    notebook_id: uuid.UUID,
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.notebook_id == notebook_id
        )
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    await db.delete(conv)
    await db.commit()


@router.delete("/conversations/{conversation_id}/messages/{message_id}", status_code=204)
async def delete_message(
    notebook_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)
    result = await db.execute(
        select(Message).where(
            Message.id == message_id, Message.conversation_id == conversation_id
        )
    )
    msg = result.scalar_one_or_none()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    await db.delete(msg)
    await db.commit()


@router.post("/chat")
async def chat(
    notebook_id: uuid.UUID,
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_user_notebook(db, notebook_id, user)

    if data.conversation_id:
        conv_result = await db.execute(
            select(Conversation).where(
                Conversation.id == data.conversation_id,
                Conversation.notebook_id == notebook_id,
            )
        )
        conversation = conv_result.scalar_one_or_none()
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = Conversation(notebook_id=notebook_id, title=data.message[:50])
        db.add(conversation)
        await db.flush()

    user_msg = Message(conversation_id=conversation.id, role="user", content=data.message)
    db.add(user_msg)
    await db.commit()

    msg_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.asc())
    )
    history = [{"role": m.role, "content": m.content} for m in msg_result.scalars().all() if m.role in ("user", "assistant")]

    async def event_generator():
        full_content = ""
        citations = []
        source_ids_used = []
        last_type = ""

        async for event in stream_chat_response(
            db, notebook_id, data.message, data.enabled_source_ids, history
        ):
            last_type = event["type"]
            if event["type"] == "token":
                full_content += event["content"]
            elif event["type"] == "citation_map":
                citations = event.get("citations", [])
                source_ids_used = event.get("source_ids_used", [])
            elif event["type"] == "done":
                full_content = event.get("content", full_content)

            yield {"event": event["type"], "data": json.dumps(event)}

        if full_content and last_type != "error":
            async with async_session() as save_db:
                conv = await save_db.get(Conversation, conversation.id)
                if conv:
                    assistant_msg = Message(
                        conversation_id=conversation.id,
                        role="assistant",
                        content=full_content,
                        citations_json=citations,
                        source_ids_used=source_ids_used,
                    )
                    save_db.add(assistant_msg)
                    if conv.title == "New chat":
                        conv.title = data.message[:50]
                    await save_db.commit()

        yield {
            "event": "meta",
            "data": json.dumps({"conversation_id": str(conversation.id)}),
        }

    return EventSourceResponse(event_generator())
