from pathlib import Path
from typing import Any

from app.services import embeddings


class FakeVector:
    def tolist(self) -> list[float]:
        return [1.0] + [0.0] * (embeddings.EMBEDDING_DIMENSION - 1)


class FakeModel:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, documents: list[str]) -> list[FakeVector]:
        self.calls.append(documents)
        return [FakeVector() for _ in documents]


def test_embedding_uses_e5_prefixes_and_checks_dimensions(monkeypatch: Any, tmp_path: Path) -> None:
    model = FakeModel()
    monkeypatch.setattr(embeddings, "_get_model", lambda cache_dir: model)

    passage_vectors = embeddings._embed(["body"], "passage", tmp_path)
    query_vectors = embeddings._embed(["question"], "query", tmp_path)

    assert passage_vectors[0][0] == 1.0
    assert query_vectors[0][0] == 1.0
    assert model.calls == [["passage: body"], ["query: question"]]
