import asyncio
import uuid

from app.services.rag.retrieval import (
    RetrievedChunk,
    _keyword_rank,
    _keyword_score,
    _rrf_merge,
    _select_diverse_chunks,
    consolidate_passages_by_page,
    is_broad_query,
    rewrite_query_for_retrieval,
)


def test_broad_query_summarize():
    assert is_broad_query("Summarize the key findings.") is True


def test_broad_query_overview():
    assert is_broad_query("Give me an overview of this document") is True


def test_specific_query():
    assert is_broad_query("What is the CAP theorem?") is False


def test_broad_main_topics():
    assert is_broad_query("What are the main topics covered?") is True


def test_consolidate_passages_by_page():
    sid = uuid.uuid4()
    chunks = [
        RetrievedChunk(uuid.uuid4(), sid, "Doc", "part a", 3, 0, 10),
        RetrievedChunk(uuid.uuid4(), sid, "Doc", "part b", 3, 11, 20),
        RetrievedChunk(uuid.uuid4(), sid, "Doc", "other page", 4, 0, 10),
    ]
    merged = consolidate_passages_by_page(chunks)
    assert len(merged) == 2
    assert merged[0].page_number == 3
    assert "part a" in merged[0].text and "part b" in merged[0].text


def test_select_diverse_chunks_spreads_across_pages():
    sid = uuid.uuid4()
    chunks: list[RetrievedChunk] = []

    for i in range(10):
        chunks.append(
            RetrievedChunk(
                uuid.uuid4(),
                sid,
                "Doc",
                f"page one chunk {i}",
                1,
                0,
                10,
                score=1.0 - i * 0.01,
            )
        )

    for i in range(5):
        chunks.append(
            RetrievedChunk(
                uuid.uuid4(),
                sid,
                "Doc",
                f"page ten scalability example {i}",
                10,
                0,
                10,
                score=0.5 - i * 0.01,
            )
        )

    selected = _select_diverse_chunks(chunks, max_chunks=15, max_per_page=2, max_per_source=5)
    pages = {c.page_number for c in selected}

    assert 10 in pages
    assert 1 in pages
    assert sum(1 for c in selected if c.page_number == 1) <= 2
    assert sum(1 for c in selected if c.page_number == 10) <= 2


def test_keyword_search_uses_all_search_queries():
    sid = uuid.uuid4()
    all_chunks = [
        RetrievedChunk(uuid.uuid4(), sid, "Doc", "consistency model definition", 4, 0, 10),
        RetrievedChunk(uuid.uuid4(), sid, "Doc", "database replication examples", 18, 0, 10),
        RetrievedChunk(uuid.uuid4(), sid, "Doc", "unrelated introduction", 1, 0, 10),
    ]

    consistency_rank = _keyword_rank(all_chunks, "consistency definition", limit=3)
    database_rank = _keyword_rank(all_chunks, "database replication examples", limit=3)

    assert consistency_rank[0].text == "consistency model definition"
    assert database_rank[0].text == "database replication examples"
    assert _keyword_score("consistency definition", "consistency model definition") > _keyword_score(
        "consistency definition", "database replication examples"
    )


def test_rrf_scores_preserved_on_chunks():
    id_a = uuid.uuid4()
    id_b = uuid.uuid4()
    sid = uuid.uuid4()

    chunk_a = RetrievedChunk(id_a, sid, "Doc", "alpha", 1, 0, 10, score=0.9)
    chunk_b = RetrievedChunk(id_b, sid, "Doc", "beta", 2, 0, 10, score=0.8)

    merged = _rrf_merge([[chunk_a, chunk_b], [chunk_a]])

    assert merged[0].chunk_id == id_a
    assert merged[0].score > merged[1].score
    assert all(chunk.score > 0 for chunk in merged)


def test_rewrite_query_fallback():
    result = asyncio.run(
        rewrite_query_for_retrieval(
            "what about the second approach?",
            [{"role": "user", "content": "Explain CAP theorem"}, {"role": "assistant", "content": "CAP is..."}],
            None,
        )
    )
    assert result == "what about the second approach?"
