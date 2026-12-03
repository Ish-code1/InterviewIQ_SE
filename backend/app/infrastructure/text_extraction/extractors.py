"""PDF, DOCX, and composite resume text extractors."""

from io import BytesIO

from app.domain.errors import ExtractionError
from docx import Document
from pypdf import PdfReader

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class PdfTextExtractor:
    """Extracts plain text from PDF bytes."""

    def extract(self, content: bytes, mime_type: str) -> str:
        """Extract text from a PDF document."""
        if mime_type != PDF_MIME:
            raise ExtractionError("Unsupported MIME type for PDF extractor")
        try:
            reader = PdfReader(BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
        except Exception as exc:
            raise ExtractionError("Failed to parse PDF file") from exc
        if not text:
            raise ExtractionError("No readable text found in PDF")
        return text


class DocxTextExtractor:
    """Extracts plain text from DOCX bytes."""

    def extract(self, content: bytes, mime_type: str) -> str:
        """Extract text from a DOCX document."""
        if mime_type != DOCX_MIME:
            raise ExtractionError("Unsupported MIME type for DOCX extractor")
        try:
            doc = Document(BytesIO(content))
            text = "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()
        except Exception as exc:
            raise ExtractionError("Failed to parse DOCX file") from exc
        if not text:
            raise ExtractionError("No readable text found in DOCX")
        return text


class CompositeResumeTextExtractor:
    """Dispatches resume extraction by MIME type."""

    def __init__(self) -> None:
        self._pdf = PdfTextExtractor()
        self._docx = DocxTextExtractor()

    def extract(self, content: bytes, mime_type: str) -> str:
        """Extract plain text for supported resume MIME types."""
        if mime_type == PDF_MIME:
            return self._pdf.extract(content, mime_type)
        if mime_type == DOCX_MIME:
            return self._docx.extract(content, mime_type)
        raise ExtractionError(f"Unsupported resume MIME type: {mime_type}")
