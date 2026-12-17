from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
async def client(tmp_path: Path) -> AsyncIterator[AsyncClient]:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>spa</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("secret")
    app = create_app(Settings(static_dir=str(dist)))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver") as c:
        yield c


async def test_serves_index_and_assets(client: AsyncClient) -> None:
    assert (await client.get("/")).text == "<html>spa</html>"
    assert (await client.get("/assets/app.js")).text == "console.log(1)"


async def test_unknown_routes_fall_back_to_index(client: AsyncClient) -> None:
    assert (await client.get("/notebooks/42")).text == "<html>spa</html>"


async def test_unknown_api_routes_are_404_not_index(client: AsyncClient) -> None:
    assert (await client.get("/api/does-not-exist")).status_code == 404
    assert (await client.get("/api/health")).json() == {"status": "ok"}


async def test_cannot_escape_the_static_directory(client: AsyncClient) -> None:
    for path in ("/..%2Fsecret.txt", "/%2e%2e/secret.txt", "/assets/..%2F..%2Fsecret.txt"):
        response = await client.get(path)
        assert "secret" not in response.text
