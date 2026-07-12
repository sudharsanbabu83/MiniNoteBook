import re
from dataclasses import dataclass
from functools import lru_cache

import tiktoken


@lru_cache(maxsize=1)
def _get_encoding():
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    try:
        return len(_get_encoding().encode(text))
    except Exception:
        return max(1, len(text) // 4)


def count_words(text: str) -> int:
    return len(text.split())


@dataclass
class TextChunk:
    text: str
    chunk_index: int
    token_count: int
    page_number: int | None = None
    start_offset: int | None = None
    end_offset: int | None = None


def chunk_text(
    text: str,
    chunk_size: int = 800,
    overlap: int = 100,
    page_number: int | None = None,
) -> list[TextChunk]:
    paragraphs = re.split(r"\n\s*\n", text)
    chunks: list[TextChunk] = []
    current = ""
    current_tokens = 0
    chunk_index = 0
    start_offset = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        para_tokens = count_tokens(para)

        if current_tokens + para_tokens > chunk_size and current:
            chunks.append(
                TextChunk(
                    text=current.strip(),
                    chunk_index=chunk_index,
                    token_count=current_tokens,
                    page_number=page_number,
                    start_offset=start_offset,
                    end_offset=start_offset + len(current),
                )
            )
            chunk_index += 1
            overlap_text = current[-overlap * 4 :] if len(current) > overlap * 4 else current
            start_offset += len(current) - len(overlap_text)
            current = overlap_text + "\n\n" + para
            current_tokens = count_tokens(current)
        else:
            current = (current + "\n\n" + para).strip() if current else para
            current_tokens = count_tokens(current)

    if current.strip():
        chunks.append(
            TextChunk(
                text=current.strip(),
                chunk_index=chunk_index,
                token_count=current_tokens,
                page_number=page_number,
                start_offset=start_offset,
                end_offset=start_offset + len(current),
            )
        )

    return chunks
