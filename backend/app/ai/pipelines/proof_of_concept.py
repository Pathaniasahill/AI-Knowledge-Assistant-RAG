import asyncio
from pathlib import Path

from app.ai.chunking.recursive import TokenChunker
from app.ai.parsers.documents import DocumentParser
from app.ai.prompts.rag import GROUNDED_ANSWER_PROMPT, INSUFFICIENT_CONTEXT
from app.ai.providers.base import EmbeddingProvider, LLMProvider
from app.ai.retrieval.context import build_context, validate_citations
from app.ai.types import RagAnswer, RetrievalScope
from app.ai.vector_store.qdrant import QdrantVectorStore
from app.core.exceptions import AppError


class ProofOfConceptPipeline:
    """Local developer pipeline, not a replacement for authenticated ingestion services.

    All vectors are prepared before a single document upsert. Production ingestion
    will use durable jobs and PostgreSQL active-version coordination in Phase 3.
    """

    def __init__(
        self,
        parser: DocumentParser,
        chunker: TokenChunker,
        embeddings: EmbeddingProvider,
        llm: LLMProvider,
        store: QdrantVectorStore,
        top_k: int,
        context_tokens: int,
        min_score: float = 0.2,
    ):
        self.parser = parser
        self.chunker = chunker
        self.embeddings = embeddings
        self.llm = llm
        self.store = store
        self.top_k = top_k
        self.context_tokens = context_tokens
        self.min_score = min_score

    async def ingest(self, path: Path, scope: RetrievalScope) -> int:
        document = await asyncio.to_thread(self.parser.parse, path)
        chunks = await asyncio.to_thread(self.chunker.split, document, scope)
        result = await self.embeddings.embed([chunk.text for chunk in chunks])
        await asyncio.to_thread(self.store.ensure_collection)
        await asyncio.to_thread(self.store.upsert, scope, chunks, result.vectors)
        return len(chunks)

    async def answer(self, question: str, scope: RetrievalScope) -> RagAnswer:
        if not question.strip() or self.chunker.count_tokens(question) > 2000:
            raise AppError("INVALID_QUESTION", "Provide a question of at most 2000 tokens", 422)
        query = await self.embeddings.embed([question])
        if len(query.vectors) != 1:
            raise AppError(
                "INVALID_EMBEDDINGS", "Provider returned an invalid query vector count", 502
            )
        hits = await asyncio.to_thread(
            self.store.search, scope, query.vectors[0], self.top_k, self.min_score
        )
        context, citations = build_context(hits, self.chunker, self.context_tokens)
        if not citations:
            return RagAnswer(INSUFFICIENT_CONTEXT, (), None)
        generation = await self.llm.generate(GROUNDED_ANSWER_PROMPT, question, context)
        used_citations = validate_citations(generation.text, citations)
        return RagAnswer(generation.text, used_citations, generation.usage)
