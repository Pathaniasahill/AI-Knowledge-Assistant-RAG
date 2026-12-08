from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class SourcePage:
    text: str
    page_number: int | None = None
    section_heading: str | None = None


@dataclass(frozen=True)
class ParsedDocument:
    file_name: str
    checksum: str
    pages: tuple[SourcePage, ...]


@dataclass(frozen=True)
class RetrievalScope:
    user_id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    index_version: int = 1


@dataclass(frozen=True)
class Chunk:
    id: UUID
    index: int
    text: str
    token_count: int
    file_name: str
    page_number: int | None
    section_heading: str | None


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: Chunk
    score: float


@dataclass(frozen=True)
class Citation:
    label: str
    chunk_id: UUID
    source_name: str
    page_number: int | None
    section_heading: str | None
    excerpt: str
    score: float


@dataclass(frozen=True)
class ProviderUsage:
    input_tokens: int
    output_tokens: int = 0


@dataclass(frozen=True)
class Generation:
    text: str
    usage: ProviderUsage | None


@dataclass(frozen=True)
class Embeddings:
    vectors: list[list[float]]
    usage: ProviderUsage | None


@dataclass(frozen=True)
class RagAnswer:
    answer: str
    citations: tuple[Citation, ...]
    usage: ProviderUsage | None
