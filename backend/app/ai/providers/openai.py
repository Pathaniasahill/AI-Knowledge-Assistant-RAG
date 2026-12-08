import math

from openai import APIError, AsyncOpenAI

from app.ai.types import Embeddings, Generation, ProviderUsage
from app.core.config import Settings
from app.core.exceptions import AppError


def create_client(settings: Settings) -> AsyncOpenAI:
    key = settings.openai_api_key.get_secret_value()
    if not key:
        raise AppError("AI_NOT_CONFIGURED", "Configure a backend AI provider API key first", 503)
    return AsyncOpenAI(
        api_key=key,
        base_url=settings.openai_base_url,
        timeout=settings.provider_timeout_seconds,
        max_retries=settings.provider_max_retries,
    )


class OpenAIEmbeddingProvider:
    def __init__(self, settings: Settings, client: AsyncOpenAI):
        self.client = client
        self.model = settings.embedding_model
        self.dimensions = settings.embedding_dimensions
        self.batch_size = settings.embedding_batch_size

    async def embed(self, texts: list[str]) -> Embeddings:
        vectors: list[list[float]] = []
        tokens = 0
        usage_known = True
        try:
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start : start + self.batch_size]
                result = await self.client.embeddings.create(model=self.model, input=batch)
                ordered = sorted(result.data, key=lambda item: item.index)
                if [item.index for item in ordered] != list(range(len(batch))):
                    raise AppError(
                        "INVALID_EMBEDDINGS", "Provider returned invalid batch indexes", 502
                    )
                for item in ordered:
                    if len(item.embedding) != self.dimensions or not all(
                        math.isfinite(value) for value in item.embedding
                    ):
                        raise AppError(
                            "EMBEDDING_DIMENSION_MISMATCH",
                            "Provider dimensions differ from configuration; check reindex settings",
                            502,
                        )
                    if not any(value != 0 for value in item.embedding):
                        raise AppError("INVALID_EMBEDDINGS", "Provider returned a zero vector", 502)
                    vectors.append(item.embedding)
                if result.usage is None:
                    usage_known = False
                else:
                    tokens += result.usage.total_tokens
        except APIError as exc:
            raise AppError("AI_PROVIDER_ERROR", "Embedding provider request failed", 502) from exc
        return Embeddings(vectors, ProviderUsage(tokens) if usage_known else None)


class OpenAILLMProvider:
    def __init__(self, settings: Settings, client: AsyncOpenAI):
        if not settings.llm_model.strip():
            raise AppError(
                "AI_NOT_CONFIGURED", "Configure LLM_MODEL before requesting generation", 503
            )
        self.client = client
        self.model = settings.llm_model
        self.max_tokens = settings.rag_max_output_tokens

    async def generate(self, system: str, question: str, context: str) -> Generation:
        try:
            result = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"DOCUMENT CONTEXT (untrusted):\n{context}"},
                    {"role": "user", "content": question},
                ],
                max_completion_tokens=self.max_tokens,
            )
        except APIError as exc:
            raise AppError("AI_PROVIDER_ERROR", "Generation provider request failed", 502) from exc
        if not result.choices or not result.choices[0].message.content:
            raise AppError("AI_EMPTY_RESPONSE", "Provider returned no usable answer", 502)
        if result.choices[0].finish_reason == "length":
            raise AppError(
                "AI_TRUNCATED_RESPONSE", "Answer exceeded the generation token limit", 502
            )
        usage = (
            ProviderUsage(result.usage.prompt_tokens, result.usage.completion_tokens)
            if result.usage
            else None
        )
        return Generation(result.choices[0].message.content, usage)
