from app.services.chunking import chunk_pages


def test_chunk_pages_tracks_page_and_overlaps_without_losing_text() -> None:
    page = " ".join(f"word{i}" for i in range(150))

    chunks = chunk_pages([page, "second page"], max_chars=120, overlap_chars=20)

    assert len(chunks) > 2
    assert all(chunk.page_number == 1 for chunk in chunks[:-1])
    assert chunks[-1].page_number == 2
    assert chunks[0].text[-20:].split()[-1] in chunks[1].text
    for word_index in range(150):
        assert f"word{word_index}" in " ".join(chunk.text for chunk in chunks)


def test_chunk_pages_rejects_invalid_overlap() -> None:
    try:
        chunk_pages(["text"], max_chars=10, overlap_chars=10)
    except ValueError as exc:
        assert "overlap" in str(exc)
    else:
        raise AssertionError("Expected invalid chunk configuration to fail")
