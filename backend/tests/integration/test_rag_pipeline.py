import json
import os
from uuid import uuid4

import pytest
from qdrant_client import QdrantClient, models

from app.ai.chunking.recursive import TokenChunker
from app.ai.parsers.documents import DocumentParser
from app.ai.pipelines.proof_of_concept import ProofOfConceptPipeline
from app.ai.prompts.rag import INSUFFICIENT_CONTEXT
from app.ai.retrieval.context import build_context, validate_citations
from app.ai.types import Embeddings, Generation, RetrievalScope
from app.ai.vector_store.qdrant import QdrantVectorStore, collection_name
from app.core.exceptions import AppError
from scripts.generate_sample import generate


class TestOnlyEmbeddings:
    __test__ = False
    model = "test-only-bag-of-words"
    dimensions = 4

    async def embed(self, texts):
        vectors = []
        for text in texts:
            words = text.lower()
            vectors.append(
                [
                    float(words.count(word)) + 0.01
                    for word in ("leave", "remote", "equipment", "security")
                ]
            )
        return Embeddings(vectors, None)


class TestOnlyLLM:
    __test__ = False

    def __init__(self, response="Annual leave is 24 days [S1]."):
        self.calls = []
        self.response = response

    async def generate(self, system, question, context):
        self.calls.append((system, question, context))
        return Generation(self.response, None)


@pytest.fixture(params=["local", "server"])
def vector_store(request):
    if request.param == "server":
        url = os.getenv("QDRANT_TEST_URL")
        if not url:
            pytest.skip("Set QDRANT_TEST_URL to opt into a disposable server collection")
        client = QdrantClient(url=url)
    else:
        client = QdrantClient(":memory:")
    name = f"knowbase_test_{uuid4().hex}"
    store = QdrantVectorStore(client, name, 4, TestOnlyEmbeddings.model, request.param == "server")
    yield store
    # Only remove this test's randomly named collection; never clear shared storage.
    if client.collection_exists(name):
        client.delete_collection(name)
    client.close()


@pytest.fixture
def pipeline(vector_store):
    return ProofOfConceptPipeline(
        DocumentParser(1024 * 1024),
        TokenChunker(120, 20),
        TestOnlyEmbeddings(),
        TestOnlyLLM(),
        vector_store,
        top_k=4,
        context_tokens=2000,
    )


async def test_pdf_to_grounded_answer_and_idempotent_indexing(tmp_path, pipeline):
    path = tmp_path / "sample.pdf"
    generate(path)
    scope = RetrievalScope(uuid4(), uuid4(), uuid4())
    count = await pipeline.ingest(path, scope)
    await pipeline.ingest(path, scope)
    assert pipeline.store.client.count(pipeline.store.collection, exact=True).count == count
    answer = await pipeline.answer("How much annual leave is available?", scope)
    assert answer.citations[0].label == "S1"
    assert answer.citations[0].page_number == 1
    context = pipeline.llm.calls[0][2]
    assert "24 days" in context
    assert "source_id" in context


async def test_cross_user_knowledge_base_document_and_version_are_isolated(tmp_path, pipeline):
    path = tmp_path / "sample.pdf"
    generate(path)
    scope = RetrievalScope(uuid4(), uuid4(), uuid4())
    await pipeline.ingest(path, scope)
    denied_scopes = [
        RetrievalScope(uuid4(), scope.knowledge_base_id, scope.document_id),
        RetrievalScope(scope.user_id, uuid4(), scope.document_id),
        RetrievalScope(scope.user_id, scope.knowledge_base_id, uuid4()),
        RetrievalScope(scope.user_id, scope.knowledge_base_id, scope.document_id, 2),
    ]
    for other in denied_scopes:
        answer = await pipeline.answer("What is the annual leave policy?", other)
        assert not answer.citations
        assert "insufficient" in answer.answer
    assert pipeline.llm.calls == []


async def test_unready_vectors_are_never_used(tmp_path, pipeline):
    path = tmp_path / "sample.pdf"
    generate(path)
    scope = RetrievalScope(uuid4(), uuid4(), uuid4())
    await pipeline.ingest(path, scope)
    pipeline.store.client.set_payload(
        pipeline.store.collection,
        payload={"status": "INDEXING"},
        points=models.FilterSelector(filter=pipeline.store._filter(scope)),
        wait=True,
    )
    answer = await pipeline.answer("What is the leave policy?", scope)
    assert not answer.citations
    assert pipeline.llm.calls == []


async def test_hallucinated_citations_are_rejected(tmp_path, pipeline):
    path = tmp_path / "sample.pdf"
    generate(path)
    scope = RetrievalScope(uuid4(), uuid4(), uuid4())
    await pipeline.ingest(path, scope)
    pipeline.llm.response = "The answer is elsewhere [S999]."
    with pytest.raises(AppError) as error:
        await pipeline.answer("What is the leave policy?", scope)
    assert error.value.code == "INVALID_CITATION"


async def test_context_is_bounded_and_budget_too_small_skips_generation(tmp_path, pipeline):
    path = tmp_path / "sample.pdf"
    generate(path)
    scope = RetrievalScope(uuid4(), uuid4(), uuid4())
    await pipeline.ingest(path, scope)
    query = await pipeline.embeddings.embed(["leave"])
    hits = pipeline.store.search(scope, query.vectors[0], 4, 0)
    context, citations = build_context(hits, pipeline.chunker, 200)
    assert pipeline.chunker.count_tokens(context) <= 200
    assert citations
    for line in context.splitlines():
        assert json.loads(line)["source_id"] in {citation.label for citation in citations}
    pipeline.context_tokens = 1
    answer = await pipeline.answer("What is the leave policy?", scope)
    assert "insufficient" in answer.answer
    assert not pipeline.llm.calls


def test_collection_fingerprint_changes_when_embedding_space_or_chunking_changes():
    original = collection_name("kb", "model-a", 4, 500, 100)
    assert original != collection_name("kb", "model-b", 4, 500, 100)
    assert original != collection_name("kb", "model-a", 8, 500, 100)
    assert original != collection_name("kb", "model-a", 4, 600, 100)


def test_unknown_citation_is_invalid_even_without_retrieved_sources():
    with pytest.raises(AppError):
        validate_citations("Private answer [S1]", ())


def test_answer_without_citations_is_rejected():
    with pytest.raises(AppError) as error:
        validate_citations("A confident unsupported claim", ())
    assert error.value.code == "MISSING_CITATION"


async def test_provider_insufficient_context_response_has_no_invented_citations(tmp_path, pipeline):
    path = tmp_path / "sample.pdf"
    generate(path)
    scope = RetrievalScope(uuid4(), uuid4(), uuid4())
    await pipeline.ingest(path, scope)
    pipeline.llm.response = INSUFFICIENT_CONTEXT
    answer = await pipeline.answer("What is the meal reimbursement limit?", scope)
    assert answer.answer == INSUFFICIENT_CONTEXT
    assert answer.citations == ()
