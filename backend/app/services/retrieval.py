import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Notebook, Source


@dataclass(frozen=True)
class RetrievedChunk:
    id: uuid.UUID
    source_id: uuid.UUID
    filename: str
    page_number: int
    text: str
    score: float


async def search_chunks(
    db: AsyncSession,
    owner_id: uuid.UUID,
    notebook_id: uuid.UUID,
    query: str,
    query_embedding: list[float],
    limit: int,
    score_threshold: float,
) -> list[RetrievedChunk]:
    lexical_query = func.websearch_to_tsquery("simple", query)
    lexical_score = func.ts_rank_cd(Chunk.search_vector, lexical_query)
    semantic_score = 1 - Chunk.embedding.cosine_distance(query_embedding)
    combined_score = semantic_score * 0.8 + func.least(lexical_score, 1.0) * 0.2
    rows = (
        await db.execute(
            select(
                Chunk.id,
                Chunk.source_id,
                Source.filename,
                Chunk.page_number,
                Chunk.text,
                combined_score.label("score"),
            )
            .join(Source, Source.id == Chunk.source_id)
            .join(Notebook, Notebook.id == Source.notebook_id)
            .where(
                Notebook.owner_id == owner_id,
                Notebook.id == notebook_id,
                Source.status == "ready",
            )
            .order_by(combined_score.desc())
            .limit(limit)
        )
    ).all()
    return [
        RetrievedChunk(
            id=row.id,
            source_id=row.source_id,
            filename=row.filename,
            page_number=row.page_number,
            text=row.text,
            score=float(row.score),
        )
        for row in rows
        if row.score is not None and float(row.score) >= score_threshold
    ]
