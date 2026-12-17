import uuid

from app.services.citations import validate_citations
from app.services.retrieval import RetrievedChunk


def test_citation_validation_removes_unretrieved_markers_and_deduplicates() -> None:
    chunk = RetrievedChunk(
        id=uuid.uuid4(),
        source_id=uuid.uuid4(),
        filename="report.pdf",
        page_number=3,
        text="  Important   evidence from the source.  ",
        score=0.8,
    )

    result = validate_citations("Supported [1]. Invalid [99]. Again [1].", [chunk])

    assert result.text == "Supported [1]. Invalid . Again [1]."
    assert result.citations == [
        {
            "number": 1,
            "source_id": str(chunk.source_id),
            "filename": "report.pdf",
            "page_number": 3,
            "quote": "Important evidence from the source.",
        }
    ]
