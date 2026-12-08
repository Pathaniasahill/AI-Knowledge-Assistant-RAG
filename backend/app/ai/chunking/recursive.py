from uuid import NAMESPACE_URL, uuid5

import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ai.types import Chunk, ParsedDocument, RetrievalScope
from app.core.exceptions import AppError


class TokenChunker:
    def __init__(self, size: int, overlap: int, max_chunks: int = 10000):
        if size <= 0 or overlap < 0 or overlap >= size:
            raise ValueError("Chunk size must be positive and overlap smaller than size")
        self.encoding = tiktoken.get_encoding("cl100k_base")
        self.splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
            encoding_name="cl100k_base",
            chunk_size=size,
            chunk_overlap=overlap,
            allowed_special=set(),
            disallowed_special=(),
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        self.max_chunks = max_chunks

    def count_tokens(self, text: str) -> int:
        return len(self.encoding.encode(text, disallowed_special=()))

    def split(self, document: ParsedDocument, scope: RetrievalScope) -> tuple[Chunk, ...]:
        chunks: list[Chunk] = []
        for page in document.pages:
            normalized = page.text.replace("\r\n", "\n").replace("\x00", "").strip()
            for text in self.splitter.split_text(normalized):
                if not text.strip():
                    continue
                index = len(chunks)
                if index >= self.max_chunks:
                    raise AppError("DOCUMENT_CHUNK_LIMIT", "Document exceeds the chunk limit", 413)
                identity = (
                    f"{scope.user_id}/{scope.knowledge_base_id}/{scope.document_id}/"
                    f"{scope.index_version}/{document.checksum}/{index}/{text}"
                )
                chunks.append(
                    Chunk(
                        id=uuid5(NAMESPACE_URL, identity),
                        index=index,
                        text=text,
                        token_count=self.count_tokens(text),
                        file_name=document.file_name,
                        page_number=page.page_number,
                        section_heading=page.section_heading,
                    )
                )
        if not chunks:
            raise AppError("EMPTY_DOCUMENT", "No searchable text chunks were produced", 422)
        return tuple(chunks)
