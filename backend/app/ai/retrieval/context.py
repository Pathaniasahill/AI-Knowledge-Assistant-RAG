import json
import re

from app.ai.chunking.recursive import TokenChunker
from app.ai.prompts.rag import INSUFFICIENT_CONTEXT
from app.ai.types import Citation, RetrievedChunk
from app.core.exceptions import AppError


def build_context(
    hits: tuple[RetrievedChunk, ...], chunker: TokenChunker, budget: int
) -> tuple[str, tuple[Citation, ...]]:
    parts: list[str] = []
    citations: list[Citation] = []
    for hit in hits:
        label = f"S{len(citations) + 1}"
        # JSON escaping keeps source contents from breaking the metadata structure.
        part = json.dumps(
            {
                "source_id": label,
                "source_name": hit.chunk.file_name,
                "page_number": hit.chunk.page_number,
                "section_heading": hit.chunk.section_heading,
                "text": hit.chunk.text,
            },
            ensure_ascii=False,
        )
        candidate = "\n".join([*parts, part])
        if chunker.count_tokens(candidate) > budget:
            continue
        parts.append(part)
        citations.append(
            Citation(
                label=label,
                chunk_id=hit.chunk.id,
                source_name=hit.chunk.file_name,
                page_number=hit.chunk.page_number,
                section_heading=hit.chunk.section_heading,
                excerpt=hit.chunk.text,
                score=hit.score,
            )
        )
    return "\n".join(parts), tuple(citations)


def validate_citations(answer: str, citations: tuple[Citation, ...]) -> tuple[Citation, ...]:
    if answer.strip() == INSUFFICIENT_CONTEXT:
        return ()
    referenced = set(re.findall(r"\[(S[^\]\n]*)\]", answer))
    allowed = {citation.label for citation in citations}
    if not referenced.issubset(allowed):
        raise AppError(
            "INVALID_CITATION", "Provider cited a source outside the retrieved context", 502
        )
    if not referenced:
        raise AppError("MISSING_CITATION", "Provider answer did not cite retrieved evidence", 502)
    return tuple(citation for citation in citations if citation.label in referenced)
