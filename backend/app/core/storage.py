from pathlib import Path


def stored_pdf_path(upload_dir: Path, storage_key: str) -> Path:
    return upload_dir / f"{storage_key}.pdf"
