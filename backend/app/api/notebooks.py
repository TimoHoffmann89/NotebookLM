import uuid

from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import CurrentUser, DbDep, SettingsDep
from app.api.schemas import NotebookCreate, NotebookOut, NotebookUpdate
from app.services import notebooks

router = APIRouter(prefix="/notebooks", tags=["notebooks"])


@router.get("")
async def list_notebooks(user: CurrentUser, db: DbDep) -> list[NotebookOut]:
    items = await notebooks.list_notebooks(db, user.id)
    return [NotebookOut.model_validate(item) for item in items]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_notebook(body: NotebookCreate, user: CurrentUser, db: DbDep) -> NotebookOut:
    notebook = await notebooks.create_notebook(db, user.id, body.title)
    return NotebookOut.model_validate(notebook)


@router.get("/{notebook_id}")
async def get_notebook(notebook_id: uuid.UUID, user: CurrentUser, db: DbDep) -> NotebookOut:
    notebook = await notebooks.get_notebook(db, user.id, notebook_id)
    if notebook is None:
        raise _not_found()
    return NotebookOut.model_validate(notebook)


@router.patch("/{notebook_id}")
async def rename_notebook(
    notebook_id: uuid.UUID,
    body: NotebookUpdate,
    user: CurrentUser,
    db: DbDep,
) -> NotebookOut:
    notebook = await notebooks.rename_notebook(db, user.id, notebook_id, body.title)
    if notebook is None:
        raise _not_found()
    return NotebookOut.model_validate(notebook)


@router.delete("/{notebook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notebook(
    notebook_id: uuid.UUID, user: CurrentUser, db: DbDep, settings: SettingsDep
) -> Response:
    deleted = await notebooks.delete_notebook(db, user.id, notebook_id, settings.upload_dir)
    if not deleted:
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Notebook nicht gefunden.")
