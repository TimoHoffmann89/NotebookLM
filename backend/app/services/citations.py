import re
import uuid
from dataclasses import dataclass

from app.services.retrieval import RetrievedChunk

MARKER_PATTERN = re.compile(r"\[(\d+)\]")


@dataclass(frozen=True)
class ValidatedAnswer:
    text: str
    citations: list[dict[str, str | int]]


def validate_citations(answer: str, chunks: list[RetrievedChunk]) -> ValidatedAnswer:
    available = {number: chunk for number, chunk in enumerate(chunks, start=1)}
    used: set[int] = set()

    def replace_marker(match: re.Match[str]) -> str:
        number = int(match.group(1))
        if number not in available:
            return ""
        used.add(number)
        return match.group(0)

    text = MARKER_PATTERN.sub(replace_marker, answer)
    citations = [
        {
            "number": number,
            "source_id": str(chunk.source_id),
            "filename": chunk.filename,
            "page_number": chunk.page_number,
            "quote": _quote(chunk.text),
        }
        for number, chunk in available.items()
        if number in used
    ]
    return ValidatedAnswer(text=text, citations=citations)


def _quote(text: str, limit: int = 280) -> str:
    normalized = " ".join(text.split())
    return normalized if len(normalized) <= limit else normalized[: limit - 1].rstrip() + "…"


def citation_source_id(citation: dict[str, str | int]) -> uuid.UUID:
    return uuid.UUID(str(citation["source_id"]))
