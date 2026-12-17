import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import stored_pdf_path
from app.models import Notebook, Source


async def list_notebooks(db: AsyncSession, owner_id: uuid.UUID) -> list[Notebook]:
    result = await db.scalars(
        select(Notebook)
        .where(Notebook.owner_id == owner_id)
        .order_by(Notebook.updated_at.desc(), Notebook.id)
    )
    return list(result.all())


async def get_notebook(
    db: AsyncSession, owner_id: uuid.UUID, notebook_id: uuid.UUID
) -> Notebook | None:
    return await db.scalar(
        select(Notebook).where(Notebook.owner_id == owner_id, Notebook.id == notebook_id)
    )


async def create_notebook(db: AsyncSession, owner_id: uuid.UUID, title: str) -> Notebook:
    notebook = Notebook(owner_id=owner_id, title=title)
    db.add(notebook)
    await db.commit()
    await db.refresh(notebook)
    return notebook


async def rename_notebook(
    db: AsyncSession, owner_id: uuid.UUID, notebook_id: uuid.UUID, title: str
) -> Notebook | None:
    notebook = await get_notebook(db, owner_id, notebook_id)
    if notebook is None:
        return None

    notebook.title = title
    await db.commit()
    await db.refresh(notebook)
    return notebook


async def delete_notebook(
    db: AsyncSession, owner_id: uuid.UUID, notebook_id: uuid.UUID, upload_dir: Path
) -> bool:
    notebook = await get_notebook(db, owner_id, notebook_id)
    if notebook is None:
        return False

    sources = await db.scalars(select(Source).where(Source.notebook_id == notebook_id))
    for source in sources:
        stored_pdf_path(upload_dir, source.storage_key).unlink(missing_ok=True)

    await db.delete(notebook)
    await db.commit()
    return True
