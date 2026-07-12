import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class NotebookCreate(BaseModel):
    title: str = Field(default="Untitled notebook", max_length=255)
    description: str | None = None


class NotebookUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    description: str | None = None


class NotebookOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    icon: str | None
    source_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SourceOut(BaseModel):
    id: uuid.UUID
    notebook_id: uuid.UUID
    type: str
    title: str
    word_count: int
    token_count: int
    status: str
    enabled: bool
    metadata_json: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SourceUpdate(BaseModel):
    enabled: bool | None = None
    title: str | None = None


class SourceContentOut(BaseModel):
    id: uuid.UUID
    title: str
    type: str
    parsed_text: str | None
    metadata_json: dict | None = None


class UrlSourceCreate(BaseModel):
    url: str


class TextSourceCreate(BaseModel):
    title: str = "Pasted text"
    content: str


class ConversationOut(BaseModel):
    id: uuid.UUID
    notebook_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    citations_json: list | None = None
    source_ids_used: list | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationCreate(BaseModel):
    title: str = "New chat"


class ChatRequest(BaseModel):
    message: str
    conversation_id: uuid.UUID | None = None
    enabled_source_ids: list[uuid.UUID] | None = None
    regenerate: bool = False


class NoteCreate(BaseModel):
    content: str
    source_message_id: uuid.UUID | None = None


class NoteOut(BaseModel):
    id: uuid.UUID
    notebook_id: uuid.UUID
    content: str
    source_message_id: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SuggestedQuestionsOut(BaseModel):
    questions: list[str]
