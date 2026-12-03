"""Resume file validation helpers (MIME, extension, magic bytes, size)."""

from pathlib import Path

from app.domain.errors import ValidationError

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

_ALLOWED: dict[str, tuple[str, bytes]] = {
    PDF_MIME: (".pdf", b"%PDF-"),
    DOCX_MIME: (".docx", b"PK\x03\x04"),
}


def validate_resume_upload(
    filename: str,
    mime_type: str,
    content: bytes,
    max_mb: int,
) -> None:
    """Validate uploaded resume filename, MIME type, magic bytes, and size."""
    if not content:
        raise ValidationError("Uploaded resume file is empty")
    max_bytes = max_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise ValidationError(f"Resume exceeds maximum size of {max_mb} MB")
    if mime_type not in _ALLOWED:
        raise ValidationError("Only PDF and DOCX resumes are supported")
    expected_ext, magic = _ALLOWED[mime_type]
    if Path(filename).suffix.lower() != expected_ext:
        raise ValidationError(f"File extension must be {expected_ext} for {mime_type}")
    if not content.startswith(magic):
        raise ValidationError("File content does not match declared file type")
