import uuid
from collections.abc import Callable

import pymupdf
import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.storage import stored_pdf_path
from app.models import SourcePage
from app.services import sources

PASSWORD = "a-long-password"


def create_pdf(*pages: str, encrypted: bool = False) -> bytes:
    document = pymupdf.open()
    for text in pages:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    options: dict[str, object] = {}
    if encrypted:
        options = {
            "encryption": pymupdf.PDF_ENCRYPT_AES_256,
            "owner_pw": "owner-secret",
            "user_pw": "user-secret",
        }
    return document.tobytes(**options)


async def setup_notebook(client: AsyncClient, username: str = "alice") -> str:
    await client.post("/api/auth/register", json={"username": username, "password": PASSWORD})
    response = await client.post("/api/notebooks", json={"title": "Research"})
    assert response.status_code == 201
    return response.json()["id"]


async def upload(
    client: AsyncClient, notebook_id: str, content: bytes, filename: str = "research.pdf"
) -> Response:
    return await client.post(
        f"/api/notebooks/{notebook_id}/sources",
        params={"filename": filename},
        content=content,
        headers={"content-type": "application/pdf"},
    )


async def test_upload_extracts_text_and_serves_pdf_to_owner(
    client: AsyncClient, settings: Settings, db_session: AsyncSession
) -> None:
    notebook_id = await setup_notebook(client)
    pdf = create_pdf("Project evidence on page one.", "Findings on page two.")

    uploaded = await upload(client, notebook_id, pdf, r"..\private\research.pdf")

    assert uploaded.status_code == 202
    source_id = uploaded.json()["id"]
    sources = (await client.get(f"/api/notebooks/{notebook_id}/sources")).json()
    assert len(sources) == 1
    source = sources[0]
    assert source["filename"] == "research.pdf"
    assert source["size_bytes"] == len(pdf)
    assert source["page_count"] == 2
    assert source["status"] == "ready"
    assert source["error_message"] is None
    extracted_pages = await db_session.scalars(
        select(SourcePage).where(SourcePage.source_id == source_id).order_by(SourcePage.page_number)
    )
    assert [page.text.strip() for page in extracted_pages] == [
        "Project evidence on page one.",
        "Findings on page two.",
    ]

    file_response = await client.get(f"/api/notebooks/{notebook_id}/sources/{source_id}/file")
    assert file_response.status_code == 200
    assert file_response.content == pdf
    assert file_response.headers["content-type"] == "application/pdf"
    assert file_response.headers["x-content-type-options"] == "nosniff"

    stored_files = list(settings.upload_dir.glob("*.pdf"))
    assert len(stored_files) == 1
    storage_key = stored_files[0].stem
    assert stored_files[0].read_bytes() == pdf
    deleted = await client.delete(f"/api/notebooks/{notebook_id}/sources/{source_id}")
    assert deleted.status_code == 204
    assert not (settings.upload_dir / f"{storage_key}.pdf").exists()
    assert (await client.get(f"/api/notebooks/{notebook_id}/sources")).json() == []


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"%PDF-not really a document", "beschädigt"),
        (create_pdf(""), "keine extrahierbare Textebene"),
        (create_pdf("Secret text"), "Passwortgeschützte"),
    ],
)
async def test_unprocessable_pdfs_are_marked_failed(
    client: AsyncClient, content: bytes, message: str
) -> None:
    notebook_id = await setup_notebook(client)
    pdf = create_pdf("Secret text", encrypted=True) if message.startswith("Passwort") else content

    uploaded = await upload(client, notebook_id, pdf)

    assert uploaded.status_code == 202
    source = (await client.get(f"/api/notebooks/{notebook_id}/sources")).json()[0]
    assert source["status"] == "failed"
    assert message in source["error_message"]


async def test_pdf_page_limit_is_enforced(
    client: AsyncClient,
    make_app: Callable[[Settings], FastAPI],
    settings: Settings,
    new_client: Callable[..., AsyncClient],
) -> None:
    app = make_app(settings.model_copy(update={"max_pdf_pages": 1}))
    user = new_client(target=app)
    notebook_id = await setup_notebook(user)

    response = await upload(user, notebook_id, create_pdf("Page one", "Page two"))

    assert response.status_code == 202
    source = (await user.get(f"/api/notebooks/{notebook_id}/sources")).json()[0]
    assert source["status"] == "failed"
    assert source["error_message"] == "Das PDF darf höchstens 1 Seiten haben."


async def test_upload_size_limit_and_pdf_magic_bytes(
    client: AsyncClient,
    make_app: Callable[[Settings], FastAPI],
    settings: Settings,
    new_client: Callable[..., AsyncClient],
) -> None:
    app = make_app(settings.model_copy(update={"max_upload_bytes": 64}))
    user = new_client(target=app)
    notebook_id = await setup_notebook(user)

    too_large = await upload(user, notebook_id, b"%PDF-" + b"x" * 60)
    invalid = await upload(user, notebook_id, b"not a PDF")

    assert too_large.status_code == 413
    assert invalid.status_code == 415


async def test_sources_are_private_to_the_notebook_owner(
    client: AsyncClient, new_client: Callable[..., AsyncClient]
) -> None:
    notebook_id = await setup_notebook(client)
    uploaded = await upload(client, notebook_id, create_pdf("Private source text"))
    source_id = uploaded.json()["id"]

    other_user = new_client()
    other_notebook_id = await setup_notebook(other_user, "bob")
    assert (await other_user.get(f"/api/notebooks/{notebook_id}/sources")).status_code == 404
    assert (await other_user.get(f"/api/notebooks/{other_notebook_id}/sources")).json() == []
    assert (
        await other_user.get(f"/api/notebooks/{notebook_id}/sources/{source_id}/file")
    ).status_code == 404
    assert (
        await other_user.delete(f"/api/notebooks/{notebook_id}/sources/{source_id}")
    ).status_code == 404
    sources = (await client.get(f"/api/notebooks/{notebook_id}/sources")).json()
    assert sources[0]["status"] == "ready"


async def test_source_endpoints_require_authentication(
    client: AsyncClient,
) -> None:
    notebook_id = "00000000-0000-0000-0000-000000000001"

    assert (await client.get(f"/api/notebooks/{notebook_id}/sources")).status_code == 401
    assert (await upload(client, notebook_id, create_pdf("Unauthenticated"))).status_code == 401


async def test_deleting_notebook_removes_its_uploaded_files(
    client: AsyncClient, settings: Settings
) -> None:
    notebook_id = await setup_notebook(client)
    uploaded = await upload(client, notebook_id, create_pdf("Notebook-owned file"))
    assert uploaded.status_code == 202
    files = list(settings.upload_dir.glob("*.pdf"))
    assert len(files) == 1

    deleted = await client.delete(f"/api/notebooks/{notebook_id}")

    assert deleted.status_code == 204
    assert not files[0].exists()


@pytest.mark.parametrize("initial_status", ["pending", "processing"])
async def test_unfinished_pdf_processing_is_resumed(
    client: AsyncClient,
    settings: Settings,
    db_session: AsyncSession,
    initial_status: str,
) -> None:
    notebook_id = await setup_notebook(client)
    pdf = create_pdf("Recovered source text.")
    storage_key = str(uuid.uuid4())
    path = stored_pdf_path(settings.upload_dir, storage_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pdf)
    source = await sources.create_source(
        db_session, uuid.UUID(notebook_id), "recovered.pdf", storage_key, len(pdf)
    )
    source.status = initial_status
    await db_session.commit()

    await sources.recover_unfinished_sources(
        db_session,
        settings.upload_dir,
        settings.max_pdf_pages,
        settings.embedding_cache_dir,
    )

    await db_session.refresh(source)
    assert source.status == "ready"
    assert source.page_count == 1


async def test_unexpected_processing_error_is_logged_and_marked_failed(
    client: AsyncClient,
    settings: Settings,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    notebook_id = await setup_notebook(client)
    source = await sources.create_source(
        db_session,
        uuid.UUID(notebook_id),
        "broken.pdf",
        str(uuid.uuid4()),
        10,
    )

    async def fail_processing(*args: object, **kwargs: object) -> None:
        raise RuntimeError("internal detail")

    monkeypatch.setattr(sources, "process_source", fail_processing)

    await sources.process_source_safely(
        db_session,
        source.id,
        settings.upload_dir / "missing.pdf",
        settings.max_pdf_pages,
        settings.embedding_cache_dir,
    )

    await db_session.refresh(source)
    assert source.status == "failed"
    assert source.error_message == "Die PDF-Verarbeitung ist unerwartet fehlgeschlagen."
    assert "Unexpected error while processing PDF source" in caplog.text
    assert "internal detail" in caplog.text
