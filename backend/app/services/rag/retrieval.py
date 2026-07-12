import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Chunk, Source
from app.services.ingestion.chunker import count_tokens

BROAD_QUERY_RE = re.compile(
    r"\b("
    r"summarize|summary|summarise|overview|main topics?|key (?:findings|points|ideas|themes|takeaways)|"
    r"what is (?:this|the document|it) about|explain (?:everything|all|the whole|this document)|"
    r"big picture|high.?level|entire document|whole document|all about|"
    r"compare (?:all|everything)|themes? across|major sections?"
    r")\b",
    re.IGNORECASE,
)


@dataclass
class RetrievedChunk:
    chunk_id: uuid.UUID
    source_id: uuid.UUID
    source_title: str
    text: str
    page_number: int | None
    start_offset: int | None
    end_offset: int | None
    score: float = 0.0


def is_broad_query(query: str) -> bool:
    return bool(BROAD_QUERY_RE.search(query))


REWRITE_SYSTEM_PROMPT = (
    "You rewrite user questions into standalone search queries for document retrieval. "
    "Use conversation history only when needed. Preserve the user's intent exactly. "
    "Do not answer the question. Return only the rewritten query as plain text. "
    "If the message is already standalone, return it unchanged."
)


async def rewrite_query_for_retrieval(
    query: str, history: list[dict] | None, openai_client
) -> str:
    if not openai_client:
        return query

    turns = [m for m in (history or []) if m.get("role") in ("user", "assistant")]
    if turns and turns[-1]["role"] == "user" and turns[-1].get("content") == query:
        context_turns = turns[:-1][-3:]
    else:
        context_turns = turns[-3:]

    if not context_turns:
        return query

    try:
        messages = [{"role": "system", "content": REWRITE_SYSTEM_PROMPT}]
        for msg in context_turns:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": query})

        response = await openai_client.chat.completions.create(
            model=settings.openai_chat_model,
            messages=messages,
            temperature=0.2,
            max_tokens=200,
        )
        rewritten = (response.choices[0].message.content or "").strip()
        return rewritten if rewritten else query
    except Exception:
        return query


async def analyze_query_intent(query: str, openai_client) -> dict:
    """Use the LLM to understand query intent and produce better search phrasings."""
    result = {"broad": is_broad_query(query), "search_queries": [query]}
    if not openai_client:
        return result

    try:
        import json

        response = await openai_client.chat.completions.create(
            model=settings.openai_chat_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Analyze the user's question about their uploaded documents. "
                        "Return ONLY valid JSON with keys:\n"
                        '- "broad": true if the question needs a holistic answer across '
                        "the whole document (summaries, overviews, themes, comparisons, "
                        '"what is this about", "explain this topic end-to-end"), '
                        "false if it targets a specific fact or narrow topic.\n"
                        '- "search_queries": array of 3-4 search phrases to find relevant '
                        "passages (include synonyms, related sub-questions, and key terms)."
                    ),
                },
                {"role": "user", "content": query},
            ],
            temperature=0.2,
            max_tokens=250,
        )
        parsed = json.loads(response.choices[0].message.content or "{}")
        if isinstance(parsed.get("broad"), bool):
            result["broad"] = parsed["broad"] or result["broad"]
        extra = parsed.get("search_queries")
        if isinstance(extra, list):
            for q in extra:
                if isinstance(q, str) and q.strip() and q.strip() not in result["search_queries"]:
                    result["search_queries"].append(q.strip())
    except Exception:
        pass

    return {"broad": result["broad"], "search_queries": result["search_queries"][:4]}


STOPWORDS = {
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "is", "are", "was", "were", "be", "been", "being",
    "the", "a", "an", "and", "or", "but", "if", "then", "than",
    "do", "does", "did", "can", "could", "should", "would", "will",
    "in", "on", "at", "to", "for", "of", "with", "from", "by", "about",
    "this", "that", "these", "those", "it", "its", "they", "them", "their",
    "me", "my", "you", "your", "we", "our", "all", "any", "some",
    "explain", "describe", "tell", "give", "list", "define",
}


def _keyword_score(query: str, chunk_text: str) -> float:
    query_terms = {
        w.lower()
        for w in re.findall(r"\w+", query)
        if len(w) > 2 and w.lower() not in STOPWORDS
    }
    if not query_terms:
        return 0.0
    text_words = {w.lower() for w in re.findall(r"\w+", chunk_text)}
    overlap = len(query_terms & text_words)
    return overlap / len(query_terms)


def _keyword_rank(
    all_chunks: list[RetrievedChunk], search_query: str, limit: int = 25
) -> list[RetrievedChunk]:
    ranked = sorted(
        all_chunks,
        key=lambda c: _keyword_score(search_query, c.text),
        reverse=True,
    )[:limit]
    return [
        RetrievedChunk(
            chunk_id=c.chunk_id,
            source_id=c.source_id,
            source_title=c.source_title,
            text=c.text,
            page_number=c.page_number,
            start_offset=c.start_offset,
            end_offset=c.end_offset,
            score=_keyword_score(search_query, c.text),
        )
        for c in ranked
    ]


def _select_diverse_chunks(
    chunks: list[RetrievedChunk],
    max_chunks: int = 15,
    max_per_page: int = 2,
    max_per_source: int = 5,
) -> list[RetrievedChunk]:
    if not chunks:
        return []

    sorted_chunks = sorted(chunks, key=lambda c: c.score, reverse=True)
    selected: list[RetrievedChunk] = []
    page_counts: dict[tuple[uuid.UUID, int | None], int] = {}
    source_counts: dict[uuid.UUID, int] = {}

    for chunk in sorted_chunks:
        page_key = (chunk.source_id, chunk.page_number)
        if page_counts.get(page_key, 0) >= max_per_page:
            continue
        if source_counts.get(chunk.source_id, 0) >= max_per_source:
            continue

        selected.append(chunk)
        page_counts[page_key] = page_counts.get(page_key, 0) + 1
        source_counts[chunk.source_id] = source_counts.get(chunk.source_id, 0) + 1

        if len(selected) >= max_chunks:
            break

    return selected


async def _fetch_all_chunks(
    db: AsyncSession, notebook_id: uuid.UUID, source_ids: list[uuid.UUID]
) -> list[RetrievedChunk]:
    result = await db.execute(
        select(Chunk, Source.title)
        .join(Source, Source.id == Chunk.source_id)
        .where(Chunk.notebook_id == notebook_id, Chunk.source_id.in_(source_ids))
        .order_by(Chunk.source_id, Chunk.chunk_index)
    )
    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            source_id=chunk.source_id,
            source_title=title,
            text=chunk.text,
            page_number=chunk.page_number,
            start_offset=chunk.start_offset,
            end_offset=chunk.end_offset,
        )
        for chunk, title in result.all()
    ]


async def _vector_search(
    db: AsyncSession,
    notebook_id: uuid.UUID,
    source_ids: list[uuid.UUID],
    query_embedding: list[float],
    limit: int,
) -> list[RetrievedChunk]:
    embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"
    sql = text("""
        SELECT c.id, c.source_id, c.text, c.page_number, c.start_offset, c.end_offset, s.title,
               1 - (c.embedding <=> CAST(:embedding AS vector)) AS similarity
        FROM chunks c
        JOIN sources s ON s.id = c.source_id
        WHERE c.notebook_id = CAST(:notebook_id AS uuid)
          AND c.source_id = ANY(CAST(:source_ids AS uuid[]))
          AND c.embedding IS NOT NULL
        ORDER BY c.embedding <=> CAST(:embedding AS vector)
        LIMIT :limit
    """)
    result = await db.execute(
        sql,
        {
            "embedding": embedding_str,
            "notebook_id": str(notebook_id),
            "source_ids": [str(sid) for sid in source_ids],
            "limit": limit,
        },
    )
    rows = []
    for row in result.fetchall():
        rows.append(
            RetrievedChunk(
                chunk_id=row.id,
                source_id=row.source_id,
                source_title=row.title,
                text=row.text,
                page_number=row.page_number,
                start_offset=row.start_offset,
                end_offset=row.end_offset,
                score=float(row.similarity or 0),
            )
        )
    return rows


def _rrf_merge(ranked_lists: list[list[RetrievedChunk]], k: int = 60) -> list[RetrievedChunk]:
    scores: dict[uuid.UUID, float] = {}
    items: dict[uuid.UUID, RetrievedChunk] = {}

    for ranked in ranked_lists:
        for rank, item in enumerate(ranked):
            scores[item.chunk_id] = scores.get(item.chunk_id, 0) + 1 / (k + rank + 1)
            items[item.chunk_id] = item

    merged = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)
    return [
        RetrievedChunk(
            chunk_id=items[cid].chunk_id,
            source_id=items[cid].source_id,
            source_title=items[cid].source_title,
            text=items[cid].text,
            page_number=items[cid].page_number,
            start_offset=items[cid].start_offset,
            end_offset=items[cid].end_offset,
            score=scores[cid],
        )
        for cid in merged
    ]


def _neighbor_score(
    chunk_id: uuid.UUID,
    source_id: uuid.UUID,
    page_number: int | None,
    chunk_index: int | None,
    hit_scores: dict[uuid.UUID, float],
    parents: list[RetrievedChunk],
    parent_indices: dict[uuid.UUID, int],
    window: int,
    factor: float,
) -> float:
    if chunk_id in hit_scores:
        return hit_scores[chunk_id]

    best = 0.0
    for parent in parents:
        if parent.source_id != source_id:
            continue
        if page_number is not None and parent.page_number is not None:
            if abs(parent.page_number - page_number) <= window:
                best = max(best, parent.score)
        elif chunk_index is not None and parent.chunk_id in parent_indices:
            if abs(parent_indices[parent.chunk_id] - chunk_index) <= window:
                best = max(best, parent.score)

    return best * factor if best > 0 else 0.0


async def _expand_neighbors(
    db: AsyncSession,
    chunks: list[RetrievedChunk],
    window: int = 1,
    neighbor_score_factor: float = 0.9,
) -> list[RetrievedChunk]:
    if not chunks:
        return []

    hit_scores = {c.chunk_id: c.score for c in chunks}
    page_targets: dict[uuid.UUID, set[int]] = {}
    chunk_ids = [c.chunk_id for c in chunks]

    for chunk in chunks:
        if chunk.page_number is not None:
            for offset in range(-window, window + 1):
                page = chunk.page_number + offset
                if page >= 1:
                    page_targets.setdefault(chunk.source_id, set()).add(page)

    if page_targets:
        source_ids = list(page_targets.keys())
        all_result = await db.execute(
            select(Chunk, Source.title)
            .join(Source, Source.id == Chunk.source_id)
            .where(Chunk.source_id.in_(source_ids))
            .order_by(Chunk.source_id, Chunk.chunk_index)
        )

        expanded: list[RetrievedChunk] = []
        seen: set[uuid.UUID] = set()
        for chunk, title in all_result.all():
            pages = page_targets.get(chunk.source_id)
            if not pages or chunk.page_number not in pages:
                continue
            if chunk.id in seen:
                continue
            seen.add(chunk.id)
            expanded.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    source_id=chunk.source_id,
                    source_title=title,
                    text=chunk.text,
                    page_number=chunk.page_number,
                    start_offset=chunk.start_offset,
                    end_offset=chunk.end_offset,
                    score=_neighbor_score(
                        chunk.id,
                        chunk.source_id,
                        chunk.page_number,
                        chunk.chunk_index,
                        hit_scores,
                        chunks,
                        {},
                        window,
                        neighbor_score_factor,
                    ),
                )
            )
        if expanded:
            return expanded

    result = await db.execute(select(Chunk).where(Chunk.id.in_(chunk_ids)))
    selected = {c.id: c for c in result.scalars().all()}
    if not selected:
        return chunks

    parent_indices = {cid: c.chunk_index for cid, c in selected.items()}

    pairs: set[tuple[uuid.UUID, int]] = set()
    for chunk in selected.values():
        for offset in range(-window, window + 1):
            pairs.add((chunk.source_id, chunk.chunk_index + offset))

    source_ids = list({p[0] for p in pairs})
    all_result = await db.execute(
        select(Chunk, Source.title)
        .join(Source, Source.id == Chunk.source_id)
        .where(Chunk.source_id.in_(source_ids))
    )

    by_key = {(c.source_id, c.chunk_index): (c, title) for c, title in all_result.all()}
    ordered_keys = sorted(pairs, key=lambda x: (str(x[0]), x[1]))

    expanded: list[RetrievedChunk] = []
    seen: set[uuid.UUID] = set()
    for key in ordered_keys:
        if key not in by_key:
            continue
        chunk, title = by_key[key]
        if chunk.id in seen:
            continue
        seen.add(chunk.id)
        expanded.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                source_id=chunk.source_id,
                source_title=title,
                text=chunk.text,
                page_number=chunk.page_number,
                start_offset=chunk.start_offset,
                end_offset=chunk.end_offset,
                score=_neighbor_score(
                    chunk.id,
                    chunk.source_id,
                    chunk.page_number,
                    chunk.chunk_index,
                    hit_scores,
                    chunks,
                    parent_indices,
                    window,
                    neighbor_score_factor,
                ),
            )
        )
    return expanded


def _pack_sources_full_text(sources: list[Source], token_budget: int) -> list[RetrievedChunk]:
    """Include as much full source text as fits — best for broad / holistic questions."""
    packed: list[RetrievedChunk] = []
    remaining = token_budget

    for source in sources:
        if not source.parsed_text or remaining <= 500:
            break
        text_content = source.parsed_text.strip()
        tokens = count_tokens(text_content)

        if tokens <= remaining:
            packed.append(
                RetrievedChunk(
                    chunk_id=uuid.uuid4(),
                    source_id=source.id,
                    source_title=source.title,
                    text=text_content,
                    page_number=None,
                    start_offset=0,
                    end_offset=len(text_content),
                )
            )
            remaining -= tokens
        else:
            # Split into large segments (~6k tokens) preserving paragraphs
            parts = re.split(r"\n\s*\n", text_content)
            current = ""
            for part in parts:
                candidate = (current + "\n\n" + part).strip() if current else part
                if count_tokens(candidate) > min(remaining, 6000) and current:
                    packed.append(
                        RetrievedChunk(
                            chunk_id=uuid.uuid4(),
                            source_id=source.id,
                            source_title=source.title,
                            text=current,
                            page_number=None,
                            start_offset=None,
                            end_offset=None,
                        )
                    )
                    remaining -= count_tokens(current)
                    current = part
                    if remaining <= 500:
                        break
                else:
                    current = candidate
            if current and remaining > 500:
                packed.append(
                    RetrievedChunk(
                        chunk_id=uuid.uuid4(),
                        source_id=source.id,
                        source_title=source.title,
                        text=current,
                        page_number=None,
                        start_offset=None,
                        end_offset=None,
                    )
                )
                remaining -= count_tokens(current)

    return packed


async def expand_search_queries(query: str, openai_client, preset: list[str] | None = None) -> list[str]:
    """Generate alternate search phrasings to improve recall."""
    if preset:
        return preset[:4]
    queries = [query]
    if not openai_client:
        return queries

    try:
        response = await openai_client.chat.completions.create(
            model=settings.openai_chat_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Generate 3 alternative search queries to retrieve relevant passages "
                        "from documents. Return ONLY a JSON array of strings. "
                        "Include the original intent but rephrase with synonyms and sub-questions."
                    ),
                },
                {"role": "user", "content": query},
            ],
            temperature=0.3,
            max_tokens=200,
        )
        import json

        content = response.choices[0].message.content or "[]"
        extra = json.loads(content)
        if isinstance(extra, list):
            for q in extra:
                if isinstance(q, str) and q.strip() and q.strip() not in queries:
                    queries.append(q.strip())
    except Exception:
        pass

    return queries[:4]


async def retrieve_context(
    db: AsyncSession,
    sources: list[Source],
    query: str,
    openai_client,
    history: list[dict] | None = None,
) -> list[RetrievedChunk]:
    if not sources:
        return []

    retrieval_query = await rewrite_query_for_retrieval(query, history, openai_client)
    intent = await analyze_query_intent(retrieval_query, openai_client)
    broad = intent["broad"]
    search_queries = intent["search_queries"]

    total_tokens = sum(s.token_count for s in sources)
    budget = int(settings.context_token_budget * 0.7)
    notebook_id = sources[0].notebook_id
    source_ids = [s.id for s in sources]

    # Broad questions on small/medium notebooks → full document context
    if broad and total_tokens <= budget:
        chunks = await _fetch_all_chunks(db, notebook_id, source_ids)
        if chunks:
            token_sum = sum(count_tokens(c.text) for c in chunks)
            if token_sum <= budget:
                return chunks
        return _pack_sources_full_text(sources, budget)

    has_embeddings = await db.execute(
        select(Chunk.id)
        .where(
            Chunk.notebook_id == notebook_id,
            Chunk.source_id.in_(source_ids),
            Chunk.embedding.isnot(None),
        )
        .limit(1)
    )
    use_vector = has_embeddings.scalar_one_or_none() is not None and openai_client is not None

    all_chunks = await _fetch_all_chunks(db, notebook_id, source_ids)
    ranked_lists: list[list[RetrievedChunk]] = []

    if use_vector:
        for sq in search_queries:
            emb = await openai_client.embeddings.create(
                model=settings.openai_embedding_model, input=sq
            )
            ranked_lists.append(
                await _vector_search(
                    db, notebook_id, source_ids, emb.data[0].embedding, limit=30
                )
            )

    for sq in search_queries:
        ranked_lists.append(_keyword_rank(all_chunks, sq, limit=25))

    merged = _rrf_merge(ranked_lists)[:30]
    diverse = _select_diverse_chunks(merged, max_chunks=15, max_per_page=2, max_per_source=5)
    expanded = await _expand_neighbors(db, diverse, window=1)
    expanded_sorted = sorted(expanded, key=lambda c: c.score, reverse=True)

    packed: list[RetrievedChunk] = []
    used = 0
    for chunk in expanded_sorted:
        t = count_tokens(chunk.text)
        if used + t > budget:
            break
        packed.append(chunk)
        used += t

    return packed if packed else sorted(diverse, key=lambda c: c.score, reverse=True)[:10]


def consolidate_passages_by_page(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Merge chunks that share the same page into one citable passage."""
    if not chunks:
        return []

    groups: dict[tuple[uuid.UUID, int | None], list[RetrievedChunk]] = {}
    order: list[tuple[uuid.UUID, int | None]] = []

    for chunk in chunks:
        key = (chunk.source_id, chunk.page_number)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(chunk)

    consolidated: list[RetrievedChunk] = []
    for key in order:
        group = groups[key]
        first = group[0]
        merged_text = "\n\n".join(c.text for c in group)
        consolidated.append(
            RetrievedChunk(
                chunk_id=first.chunk_id,
                source_id=first.source_id,
                source_title=first.source_title,
                text=merged_text,
                page_number=first.page_number,
                start_offset=first.start_offset,
                end_offset=group[-1].end_offset,
                score=max(c.score for c in group),
            )
        )
    return consolidated
