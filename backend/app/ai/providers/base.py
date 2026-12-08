from typing import Protocol

from app.ai.types import Embeddings, Generation


class EmbeddingProvider(Protocol):
    model: str
    dimensions: int

    async def embed(self, texts: list[str]) -> Embeddings: ...


class LLMProvider(Protocol):
    async def generate(self, system: str, question: str, context: str) -> Generation: ...
