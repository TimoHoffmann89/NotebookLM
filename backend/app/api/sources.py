import asyncio
import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import CurrentUser, DbDep, SettingsDep
from app.api.schemas import SourceOut
from app.core.storage import stored_pdf_path
from app.services import notebooks, sources

router = APIRouter(tags=["sources"])


@router.get("/notebooks/{notebook_id}/sources")
async def list_sources(notebook_id: uuid.UUID, user: CurrentUser, db: DbDep) -> list[SourceOut]:
    notebook = await notebooks.get_notebook(db, user.id, notebook_id)
    if notebook is None:
        raise _not_found()
    items = await sources.list_sources(db, user.id, notebook_id)
    return [SourceOut.model_validate(item) for item in items]


@router.post(
    "/notebooks/{notebook_id}/sources",
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_source(
    notebook_id: uuid.UUID,
    request: Request,
    background_tasks: BackgroundTasks,
    user: CurrentUser,
    db: DbDep,
    settings: SettingsDep,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
) -> SourceOut:
    notebook = await notebooks.get_notebook(db, user.id, notebook_id)
    if notebook is None:
        raise _not_found()

    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=(
                    "Das PDF darf höchstens "
                    f"{settings.max_upload_bytes // (1024 * 1024)} MB groß sein."
                ),
            )
        content.extend(chunk)

    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="Die Datei ist kein gültiges PDF.")

    storage_key = str(uuid.uuid4())
    path = stored_pdf_path(settings.upload_dir, storage_key)
    await asyncio.to_thread(path.parent.mkdir, parents=True, exist_ok=True)
    try:
        await asyncio.to_thread(path.write_bytes, bytes(content))
    except OSError:
        await asyncio.to_thread(path.unlink, missing_ok=True)
        raise

    try:
        source = await sources.create_source(db, notebook_id, filename, storage_key, len(content))
    except SQLAlchemyError:
        await asyncio.to_thread(path.unlink, missing_ok=True)
        raise

    background_tasks.add_task(
        sources.process_source_safely,
        db,
        source.id,
        path,
        settings.max_pdf_pages,
        settings.embedding_cache_dir,
    )
    return SourceOut.model_validate(source)


@router.get("/notebooks/{notebook_id}/sources/{source_id}/file")
async def get_source_file(
    notebook_id: uuid.UUID,
    source_id: uuid.UUID,
    user: CurrentUser,
    db: DbDep,
    settings: SettingsDep,
) -> FileResponse:
    source = await sources.get_source(db, user.id, source_id)
    if source is None or source.notebook_id != notebook_id:
        raise _not_found()
    if source.status != "ready":
        raise HTTPException(status_code=409, detail="Die Quelle ist noch nicht verfügbar.")

    path = stored_pdf_path(settings.upload_dir, source.storage_key)
    if not path.is_file():
        raise _not_found()
    return FileResponse(
        path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'inline; filename="source.pdf"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/notebooks/{notebook_id}/sources/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_source(
    notebook_id: uuid.UUID,
    source_id: uuid.UUID,
    user: CurrentUser,
    db: DbDep,
    settings: SettingsDep,
) -> Response:
    source = await sources.get_source(db, user.id, source_id)
    if source is None or source.notebook_id != notebook_id:
        raise _not_found()
    deleted = await sources.delete_source(db, user.id, source_id, settings.upload_dir)
    if not deleted:
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Quelle oder Notebook nicht gefunden.")
