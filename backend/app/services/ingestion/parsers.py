import io
from dataclasses import dataclass

import fitz
from docx import Document
import trafilatura

from app.services.ingestion.chunker import chunk_text, count_tokens, count_words


@dataclass
class ParseResult:
    text: str
    word_count: int
    token_count: int
    metadata: dict
    chunks_data: list


def parse_pdf(data: bytes) -> ParseResult:
    doc = fitz.open(stream=data, filetype="pdf")
    pages_text: list[str] = []
    all_chunks = []
    metadata = {"pages": doc.page_count, "page_texts": []}

    for page_num in range(doc.page_count):
        page = doc[page_num]
        text = page.get_text()
        pages_text.append(text)
        metadata["page_texts"].append({"page": page_num + 1, "length": len(text)})
        page_chunks = chunk_text(text, page_number=page_num + 1)
        all_chunks.extend(page_chunks)

    full_text = "\n\n".join(pages_text)
    doc.close()
    return ParseResult(
        text=full_text,
        word_count=count_words(full_text),
        token_count=count_tokens(full_text),
        metadata=metadata,
        chunks_data=all_chunks,
    )


def parse_docx(data: bytes) -> ParseResult:
    doc = Document(io.BytesIO(data))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    full_text = "\n\n".join(paragraphs)
    chunks = chunk_text(full_text)
    return ParseResult(
        text=full_text,
        word_count=count_words(full_text),
        token_count=count_tokens(full_text),
        metadata={"paragraph_count": len(paragraphs)},
        chunks_data=chunks,
    )


def parse_text(data: bytes | str, source_type: str = "text") -> ParseResult:
    if isinstance(data, bytes):
        text = data.decode("utf-8", errors="replace")
    else:
        text = data
    chunks = chunk_text(text)
    return ParseResult(
        text=text,
        word_count=count_words(text),
        token_count=count_tokens(text),
        metadata={"type": source_type},
        chunks_data=chunks,
    )


def parse_url(url: str) -> ParseResult:
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        raise ValueError(f"Could not fetch URL: {url}")
    text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
    if not text:
        raise ValueError(f"Could not extract content from URL: {url}")
    chunks = chunk_text(text)
    return ParseResult(
        text=text,
        word_count=count_words(text),
        token_count=count_tokens(text),
        metadata={"url": url},
        chunks_data=chunks,
    )
