import asyncio
import threading
from functools import lru_cache
from pathlib import Path

from fastembed import TextEmbedding
from fastembed.common.model_description import ModelSource, PoolingType

EMBEDDING_DIMENSION = 384
MODEL_NAME = "intfloat/multilingual-e5-small"
MODEL_FILE = "onnx/model_qint8_avx512_vnni.onnx"
MODEL_FILES = [
    "onnx/tokenizer.json",
    "onnx/tokenizer_config.json",
    "onnx/special_tokens_map.json",
    "onnx/config.json",
]
_MODEL_REGISTRATION_LOCK = threading.Lock()


class EmbeddingUnavailableError(Exception):
    pass


@lru_cache(maxsize=2)
def _get_model(cache_dir: str) -> TextEmbedding:
    with _MODEL_REGISTRATION_LOCK:
        if not any(model["model"] == MODEL_NAME for model in TextEmbedding.list_supported_models()):
            TextEmbedding.add_custom_model(
                model=MODEL_NAME,
                pooling=PoolingType.MEAN,
                normalization=True,
                sources=ModelSource(hf=MODEL_NAME),
                dim=EMBEDDING_DIMENSION,
                model_file=MODEL_FILE,
                additional_files=MODEL_FILES,
                description="Multilingual E5 small, quantized ONNX model.",
                license="mit",
                size_in_gb=0.12,
            )
        return TextEmbedding(
            model_name=MODEL_NAME,
            cache_dir=cache_dir,
            threads=4,
            cuda=False,
        )


def _embed(texts: list[str], prefix: str, cache_dir: Path) -> list[list[float]]:
    try:
        model = _get_model(str(cache_dir))
        documents = [f"{prefix}: {text}" for text in texts]
        vectors = [vector.tolist() for vector in model.embed(documents)]
    except (OSError, RuntimeError, ValueError) as exc:
        raise EmbeddingUnavailableError("Das Embedding-Modell ist nicht verfügbar.") from exc

    if len(vectors) != len(texts) or any(len(vector) != EMBEDDING_DIMENSION for vector in vectors):
        raise EmbeddingUnavailableError("Das Embedding-Modell lieferte ungültige Vektoren.")
    return vectors


async def embed_passages(texts: list[str], cache_dir: Path) -> list[list[float]]:
    return await asyncio.to_thread(_embed, texts, "passage", cache_dir)


async def embed_query(text: str, cache_dir: Path) -> list[float]:
    vectors = await asyncio.to_thread(_embed, [text], "query", cache_dir)
    return vectors[0]
