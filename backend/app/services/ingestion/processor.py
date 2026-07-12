import uuid

from openai import OpenAI
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import is_openai_configured, settings
from app.models import Chunk, Source
from app.services.ingestion.parsers import parse_docx, parse_pdf, parse_text, parse_url
from app.services.storage import storage_service

sync_engine = create_engine(settings.database_url_sync)
openai_client = OpenAI(api_key=settings.openai_api_key) if is_openai_configured() else None


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not openai_client or not texts:
        return []
    response = openai_client.embeddings.create(model=settings.openai_embedding_model, input=texts)
    return [item.embedding for item in response.data]


def process_source(source_id: uuid.UUID) -> None:
    with Session(sync_engine) as db:
        source = db.get(Source, source_id)
        if not source:
            return

        source.status = "processing"
        source.metadata_json = {k: v for k, v in (source.metadata_json or {}).items() if k != "error"}
        db.commit()

        try:
            if source.type == "url":
                url = (source.metadata_json or {}).get("url", "")
                result = parse_url(url)
            elif source.type == "pdf":
                data = storage_service.download_bytes(source.storage_key)
                result = parse_pdf(data)
            elif source.type == "docx":
                data = storage_service.download_bytes(source.storage_key)
                result = parse_docx(data)
            else:
                if source.parsed_text:
                    result = parse_text(source.parsed_text, source.type)
                elif source.storage_key:
                    data = storage_service.download_bytes(source.storage_key)
                    result = parse_text(data, source.type)
                else:
                    raise ValueError("No content to parse")

            source.parsed_text = result.text
            source.word_count = result.word_count
            source.token_count = result.token_count
            source.metadata_json = {**(source.metadata_json or {}), **result.metadata}

            db.query(Chunk).filter(Chunk.source_id == source.id).delete()

            chunk_texts = [c.text for c in result.chunks_data]
            embeddings: list[list[float]] | None = None
            embeddings_note = None

            if is_openai_configured():
                try:
                    embeddings = embed_texts(chunk_texts)
                except Exception as exc:
                    embeddings_note = f"Embeddings skipped: {exc}"
            else:
                embeddings_note = "Embeddings skipped: set a valid OPENAI_API_KEY in .env for vector search"

            for i, chunk_data in enumerate(result.chunks_data):
                embedding = embeddings[i] if embeddings else None
                chunk = Chunk(
                    source_id=source.id,
                    notebook_id=source.notebook_id,
                    chunk_index=i,
                    text=chunk_data.text,
                    token_count=chunk_data.token_count,
                    page_number=chunk_data.page_number,
                    start_offset=chunk_data.start_offset,
                    end_offset=chunk_data.end_offset,
                    embedding=embedding,
                )
                db.add(chunk)

            source.status = "ready"
            if embeddings_note:
                source.metadata_json = {
                    **(source.metadata_json or {}),
                    "embeddings_available": False,
                    "embeddings_note": embeddings_note,
                }
            else:
                source.metadata_json = {
                    **(source.metadata_json or {}),
                    "embeddings_available": True,
                }

            db.commit()
        except Exception as exc:
            source.status = "error"
            source.metadata_json = {**(source.metadata_json or {}), "error": str(exc)}
            db.commit()
