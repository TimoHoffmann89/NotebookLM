from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    page_number: int
    sequence: int
    text: str


def chunk_pages(
    pages: list[str], max_chars: int = 1200, overlap_chars: int = 160
) -> list[TextChunk]:
    if max_chars <= 0 or overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("Chunk size must be positive and overlap smaller than the chunk size.")

    chunks: list[TextChunk] = []
    sequence = 0
    for page_number, page in enumerate(pages, start=1):
        start = 0
        while start < len(page):
            end = min(start + max_chars, len(page))
            if end < len(page):
                boundary = page.rfind(" ", start + max_chars // 2, end)
                if boundary > start:
                    end = boundary

            text = page[start:end].strip()
            if text:
                chunks.append(TextChunk(page_number, sequence, text))
                sequence += 1

            if end == len(page):
                break
            start = max(start + 1, end - overlap_chars)
            while start < len(page) and page[start].isspace():
                start += 1
    return chunks
