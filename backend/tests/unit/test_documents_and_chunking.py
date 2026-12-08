from uuid import uuid4

import pymupdf
import pytest
from docx import Document

from app.ai.chunking.recursive import TokenChunker
from app.ai.parsers.documents import DocumentParser
from app.ai.types import ParsedDocument, RetrievalScope, SourcePage
from app.core.exceptions import AppError
from scripts.generate_sample import generate


def test_pdf_extracts_page_metadata_and_source_name(tmp_path):
    path = tmp_path / "synthetic.pdf"
    generate(path)
    result = DocumentParser(1024 * 1024).parse(path)
    assert result.file_name == path.name
    assert len(result.checksum) == 64
    assert [page.page_number for page in result.pages] == [1, 2]
    assert "24 days" in result.pages[0].text
    assert "600 credits" in result.pages[1].text


def test_scanned_pdf_reports_ocr_requirement(tmp_path):
    path = tmp_path / "blank.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(path)
    with pytest.raises(AppError, match="OCR") as error:
        DocumentParser(1024 * 1024).parse(path)
    assert error.value.code == "OCR_REQUIRED"


@pytest.mark.parametrize(
    "name,content,code",
    [
        ("binary.exe", b"text", "UNSUPPORTED_FILE"),
        ("broken.pdf", b"not a pdf", "INVALID_DOCUMENT"),
        ("empty.txt", b"   \n", "EMPTY_DOCUMENT"),
        ("binary.txt", b"abc\x00def", "INVALID_DOCUMENT"),
        ("broken.docx", b"bad archive", "INVALID_DOCUMENT"),
        ("broken.txt", b"\xff\xfe\xff", "INVALID_DOCUMENT"),
    ],
)
def test_rejects_invalid_documents(tmp_path, name, content, code):
    path = tmp_path / name
    path.write_bytes(content)
    with pytest.raises(AppError) as error:
        DocumentParser(1024).parse(path)
    assert error.value.code == code


def test_resource_limits_are_enforced(tmp_path):
    path = tmp_path / "large.md"
    path.write_text("a" * 101, encoding="utf-8")
    with pytest.raises(AppError) as error:
        DocumentParser(100).parse(path)
    assert error.value.code == "FILE_TOO_LARGE"


def test_docx_preserves_headings_and_tables_without_fake_pages(tmp_path):
    path = tmp_path / "manual.docx"
    doc = Document()
    doc.add_heading("Allowance", level=1)
    doc.add_paragraph("Equipment allowance is 600 credits.")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Receipt deadline"
    table.cell(0, 1).text = "30 days"
    doc.save(path)
    result = DocumentParser(1024 * 1024).parse(path)
    assert result.pages[0].section_heading == "Allowance"
    assert all(page.page_number is None for page in result.pages)
    assert "30 days" in result.pages[-1].text


def test_chunk_ids_are_stable_scoped_and_token_bounded():
    chunker = TokenChunker(64, 12)
    scope = RetrievalScope(uuid4(), uuid4(), uuid4())
    text = "Knowledge should retain its context. " * 200
    document = ParsedDocument("notes.md", "checksum", (SourcePage(text, 7),))
    first = chunker.split(document, scope)
    assert first == chunker.split(document, scope)
    assert len(first) > 1
    assert all(chunk.token_count <= 64 and chunk.page_number == 7 for chunk in first)
    assert len({chunk.id for chunk in first}) == len(first)
    other = chunker.split(
        document, RetrievalScope(uuid4(), scope.knowledge_base_id, scope.document_id)
    )
    assert {chunk.id for chunk in first}.isdisjoint(chunk.id for chunk in other)


def test_document_special_tokens_are_treated_as_text():
    chunker = TokenChunker(64, 10)
    document = ParsedDocument("text.md", "checksum", (SourcePage("Document <|endoftext|> data."),))
    assert chunker.split(document, RetrievalScope(uuid4(), uuid4(), uuid4()))


def test_chunk_limit_fails_before_embedding():
    chunker = TokenChunker(32, 4, max_chunks=1)
    document = ParsedDocument("text.md", "checksum", (SourcePage("Long document. " * 300),))
    with pytest.raises(AppError) as error:
        chunker.split(document, RetrievalScope(uuid4(), uuid4(), uuid4()))
    assert error.value.code == "DOCUMENT_CHUNK_LIMIT"
