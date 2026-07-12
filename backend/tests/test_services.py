import uuid

import pytest

from app.services.ingestion.chunker import chunk_text, count_tokens, count_words
from app.services.ingestion.url_guard import validate_url
from app.services.rag.query import Passage, extract_citations_from_text, passages_to_citation_map


def test_count_words():
    assert count_words("hello world test") == 3


def test_count_tokens():
    assert count_tokens("hello") > 0


def test_chunk_text():
    text = "Paragraph one.\n\n" + "Word " * 500 + "\n\nParagraph three."
    chunks = chunk_text(text)
    assert len(chunks) >= 1
    assert all(c.text for c in chunks)


def test_validate_url_blocks_localhost():
    with pytest.raises(ValueError):
        validate_url("http://localhost/secret")


def test_validate_url_allows_public():
    url = validate_url("https://example.com")
    assert url == "https://example.com"


def test_extract_citations():
    sid1 = uuid.uuid4()
    sid2 = uuid.uuid4()
    cid1 = uuid.uuid4()
    cid2 = uuid.uuid4()
    passages = [
        Passage(1, sid1, cid1, "Doc A", 1, "excerpt one"),
        Passage(2, sid2, cid2, "Doc B", 2, "excerpt two"),
    ]
    cmap = passages_to_citation_map(passages)
    content = "Machine learning is useful [1] and also important [2]."
    citations = extract_citations_from_text(content, cmap)
    assert len(citations) == 2
    assert citations[0]["marker"] == 1
    assert citations[1]["source_title"] == "Doc B"
