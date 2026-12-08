from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.ai.providers.openai import OpenAIEmbeddingProvider, OpenAILLMProvider, create_client
from app.core.config import Settings
from app.core.exceptions import AppError


def test_missing_key_fails_clearly_without_a_provider_call():
    with pytest.raises(AppError) as error:
        create_client(Settings(_env_file=None, openai_api_key=""))
    assert error.value.code == "AI_NOT_CONFIGURED"


def test_missing_model_fails_before_generation():
    with pytest.raises(AppError) as error:
        OpenAILLMProvider(Settings(_env_file=None, llm_model=""), SimpleNamespace())
    assert error.value.code == "AI_NOT_CONFIGURED"


@pytest.mark.parametrize("vector", [[1.0], [float("nan"), 1.0], [0.0, 0.0]])
async def test_rejects_invalid_embedding_dimensions_or_values(vector):
    response = SimpleNamespace(
        data=[SimpleNamespace(index=0, embedding=vector)],
        usage=SimpleNamespace(total_tokens=1),
    )
    client = SimpleNamespace(embeddings=SimpleNamespace(create=AsyncMock(return_value=response)))
    provider = OpenAIEmbeddingProvider(Settings(_env_file=None, embedding_dimensions=2), client)
    with pytest.raises(AppError):
        await provider.embed(["text"])


async def test_batches_embeddings_and_preserves_provider_order_and_usage():
    responses = [
        SimpleNamespace(
            data=[
                SimpleNamespace(index=1, embedding=[0.0, 1.0]),
                SimpleNamespace(index=0, embedding=[1.0, 0.0]),
            ],
            usage=SimpleNamespace(total_tokens=7),
        ),
        SimpleNamespace(
            data=[SimpleNamespace(index=0, embedding=[1.0, 1.0])],
            usage=SimpleNamespace(total_tokens=3),
        ),
    ]
    call = AsyncMock(side_effect=responses)
    provider = OpenAIEmbeddingProvider(
        Settings(_env_file=None, embedding_dimensions=2, embedding_batch_size=2),
        SimpleNamespace(embeddings=SimpleNamespace(create=call)),
    )
    result = await provider.embed(["one", "two", "three"])
    assert call.await_count == 2
    assert result.vectors == [[1, 0], [0, 1], [1, 1]]
    assert result.usage.input_tokens == 10
