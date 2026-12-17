import asyncio
import logging
import uuid
from pathlib import Path

import pymupdf
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import stored_pdf_path
from app.models import Chunk, Notebook, Source, SourcePage
from app.services import embeddings
from app.services.chunking import chunk_pages
from app.services.embeddings import EmbeddingUnavailableError

logger = logging.getLogger(__name__)


class PdfProcessingError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)


def safe_display_filename(filename: str) -> str:
    name = filename.replace("\\", "/").rsplit("/", maxsplit=1)[-1]
    printable = "".join(character for character in name if character.isprintable())
    return printable[:255] or "upload.pdf"


def extract_pdf_pages(path: Path, max_pages: int) -> list[str]:
    try:
        with pymupdf.open(path) as document:
            if document.needs_pass:
                raise PdfProcessingError("Passwortgeschützte PDFs können nicht verarbeitet werden.")
            if document.page_count > max_pages:
                raise PdfProcessingError(f"Das PDF darf höchstens {max_pages} Seiten haben.")

            pages = [page.get_text("text") for page in document]
    except (pymupdf.FileDataError, pymupdf.EmptyFileError, OSError) as exc:
        message = "Die PDF-Datei ist beschädigt oder kann nicht gelesen werden."
        raise PdfProcessingError(message) from exc

    if not any(page.strip() for page in pages):
        raise PdfProcessingError("Das PDF enthält keine extrahierbare Textebene.")
    return pages


async def list_sources(
    db: AsyncSession, owner_id: uuid.UUID, notebook_id: uuid.UUID
) -> list[Source]:
    result = await db.scalars(
        select(Source)
        .join(Notebook, Notebook.id == Source.notebook_id)
        .where(Notebook.owner_id == owner_id, Source.notebook_id == notebook_id)
        .order_by(Source.created_at.desc(), Source.id)
    )
    return list(result.all())


async def get_source(db: AsyncSession, owner_id: uuid.UUID, source_id: uuid.UUID) -> Source | None:
    return await db.scalar(
        select(Source)
        .join(Notebook, Notebook.id == Source.notebook_id)
        .where(Notebook.owner_id == owner_id, Source.id == source_id)
    )


async def create_source(
    db: AsyncSession,
    notebook_id: uuid.UUID,
    filename: str,
    storage_key: str,
    size_bytes: int,
) -> Source:
    source = Source(
        notebook_id=notebook_id,
        filename=safe_display_filename(filename),
        storage_key=storage_key,
        size_bytes=size_bytes,
        status="pending",
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    return source


async def process_source(
    db: AsyncSession,
    source_id: uuid.UUID,
    path: Path,
    max_pages: int,
    embedding_cache_dir: Path,
) -> None:
    source = await db.get(Source, source_id)
    if source is None:
        return

    source.status = "processing"
    await db.commit()
    try:
        pages = await asyncio.to_thread(extract_pdf_pages, path, max_pages)
    except PdfProcessingError as exc:
        source.status = "failed"
        source.error_message = str(exc)
        await db.commit()
        return

    chunks = chunk_pages(pages)
    try:
        vectors = await embeddings.embed_passages(
            [chunk.text for chunk in chunks], embedding_cache_dir
        )
    except EmbeddingUnavailableError:
        logger.exception("Embedding failed for PDF source %s", source_id)
        source.status = "failed"
        source.error_message = "Die Texteinbettung konnte nicht erstellt werden."
        await db.commit()
        return

    await db.execute(delete(SourcePage).where(SourcePage.source_id == source_id))
    await db.execute(delete(Chunk).where(Chunk.source_id == source_id))
    db.add_all(
        SourcePage(source_id=source_id, page_number=number, text=text)
        for number, text in enumerate(pages, start=1)
    )
    db.add_all(
        Chunk(
            source_id=source_id,
            page_number=chunk.page_number,
            sequence=chunk.sequence,
            text=chunk.text,
            embedding=vector,
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    )
    source.page_count = len(pages)
    source.status = "ready"
    source.error_message = None
    await db.commit()


async def process_source_safely(
    db: AsyncSession,
    source_id: uuid.UUID,
    path: Path,
    max_pages: int,
    embedding_cache_dir: Path,
) -> None:
    try:
        await process_source(db, source_id, path, max_pages, embedding_cache_dir)
    except Exception:
        logger.exception("Unexpected error while processing PDF source %s", source_id)
        await db.rollback()
        source = await db.get(Source, source_id)
        if source is None:
            return
        source.status = "failed"
        source.error_message = "Die PDF-Verarbeitung ist unerwartet fehlgeschlagen."
        await db.commit()


async def recover_unfinished_sources(
    db: AsyncSession,
    upload_dir: Path,
    max_pages: int,
    embedding_cache_dir: Path,
) -> None:
    source_ids = await db.scalars(
        select(Source.id).where(Source.status.in_(("pending", "processing")))
    )
    for source_id in source_ids:
        source = await db.get(Source, source_id)
        if source is None or source.status not in {"pending", "processing"}:
            continue
        await process_source_safely(
            db,
            source.id,
            stored_pdf_path(upload_dir, source.storage_key),
            max_pages,
            embedding_cache_dir,
        )


async def delete_source(
    db: AsyncSession, owner_id: uuid.UUID, source_id: uuid.UUID, upload_dir: Path
) -> bool:
    source = await get_source(db, owner_id, source_id)
    if source is None:
        return False

    path = stored_pdf_path(upload_dir, source.storage_key)
    path.unlink(missing_ok=True)
    await db.delete(source)
    await db.commit()
    return True
