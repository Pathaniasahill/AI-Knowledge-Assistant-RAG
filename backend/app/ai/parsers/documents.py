import hashlib
import zipfile
from pathlib import Path

import pymupdf
from docx import Document

from app.ai.types import ParsedDocument, SourcePage
from app.core.exceptions import AppError


class DocumentParser:
    def __init__(self, max_bytes: int, max_pages: int = 1000, max_text_chars: int = 5_000_000):
        self.max_bytes = max_bytes
        self.max_pages = max_pages
        self.max_text_chars = max_text_chars

    def parse(self, path: Path) -> ParsedDocument:
        if not path.is_file():
            raise AppError("FILE_NOT_FOUND", "The selected document does not exist", 404)
        if path.stat().st_size > self.max_bytes:
            raise AppError("FILE_TOO_LARGE", "Document exceeds the configured file-size limit", 413)
        suffix = path.suffix.lower()
        if suffix not in {".pdf", ".docx", ".txt", ".md"}:
            raise AppError(
                "UNSUPPORTED_FILE", "Supported files are PDF, DOCX, TXT, and Markdown", 415
            )
        # Read a bounded snapshot: hashing and extraction must use the same bytes.
        with path.open("rb") as source:
            content = source.read(self.max_bytes + 1)
        if len(content) > self.max_bytes:
            raise AppError("FILE_TOO_LARGE", "Document exceeds the configured file-size limit", 413)
        try:
            if suffix == ".pdf":
                pages = self._pdf(content)
            elif suffix == ".docx":
                pages = self._docx(content)
            else:
                text = content.decode("utf-8-sig")
                if "\x00" in text:
                    raise ValueError("Binary content is not a text document")
                pages = (SourcePage(text=text),)
        except AppError:
            raise
        except (ValueError, UnicodeError, RuntimeError, zipfile.BadZipFile, KeyError) as exc:
            raise AppError(
                "INVALID_DOCUMENT", "The document could not be read safely", 422
            ) from exc
        if sum(len(page.text) for page in pages) > self.max_text_chars:
            raise AppError("DOCUMENT_TEXT_LIMIT", "Extracted document text exceeds the limit", 413)
        if not any(page.text.strip() for page in pages):
            code = "OCR_REQUIRED" if suffix == ".pdf" else "EMPTY_DOCUMENT"
            message = (
                "No usable PDF text found; OCR may be required"
                if suffix == ".pdf"
                else "The document contains no usable text"
            )
            raise AppError(code, message, 422)
        return ParsedDocument(path.name, hashlib.sha256(content).hexdigest(), pages)

    def _pdf(self, content: bytes) -> tuple[SourcePage, ...]:
        if b"%PDF-" not in content[:1024]:
            raise ValueError("Missing PDF signature")
        with pymupdf.open(stream=content, filetype="pdf") as document:
            if document.needs_pass:
                raise AppError("ENCRYPTED_DOCUMENT", "Password-protected PDFs are unsupported", 422)
            if len(document) > self.max_pages:
                raise AppError("DOCUMENT_PAGE_LIMIT", "PDF exceeds the configured page limit", 413)
            pages: list[SourcePage] = []
            total = 0
            for page in document:
                text = page.get_text(sort=True)
                total += len(text)
                if total > self.max_text_chars:
                    raise AppError("DOCUMENT_TEXT_LIMIT", "Extracted text exceeds the limit", 413)
                pages.append(SourcePage(text=text, page_number=page.number + 1))
            return tuple(pages)

    def _docx(self, content: bytes) -> tuple[SourcePage, ...]:
        from io import BytesIO

        with zipfile.ZipFile(BytesIO(content)) as archive:
            if sum(info.file_size for info in archive.infolist()) > 100 * 1024 * 1024:
                raise AppError("ARCHIVE_TOO_LARGE", "Expanded DOCX exceeds the resource limit", 413)
            if "word/document.xml" not in archive.namelist():
                raise ValueError("Not a DOCX archive")
        document = Document(BytesIO(content))
        sections: list[SourcePage] = []
        heading: str | None = None
        paragraphs: list[str] = []
        for paragraph in document.paragraphs:
            if paragraph.style and paragraph.style.name.startswith("Heading"):
                if paragraphs:
                    sections.append(SourcePage("\n\n".join(paragraphs), section_heading=heading))
                heading = paragraph.text
                paragraphs = []
            if paragraph.text.strip():
                paragraphs.append(paragraph.text)
        if paragraphs:
            sections.append(SourcePage("\n\n".join(paragraphs), section_heading=heading))
        # Tables have no reliable page numbers; preserve rows as text.
        for table in document.tables:
            rows = [" | ".join(cell.text for cell in row.cells) for row in table.rows]
            sections.append(SourcePage("\n".join(rows), section_heading="Table"))
        return tuple(sections)
