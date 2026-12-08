import hashlib
import json
import math
from uuid import UUID

from qdrant_client import QdrantClient, models

from app.ai.types import Chunk, RetrievalScope, RetrievedChunk
from app.core.exceptions import AppError
from app.enums.documents import DocumentStatus


def collection_name(prefix: str, model: str, dimensions: int, size: int, overlap: int) -> str:
    # A changed embedding space or chunking configuration never silently reuses an index.
    fingerprint = hashlib.sha256(
        json.dumps([model, dimensions, size, overlap], separators=(",", ":")).encode()
    ).hexdigest()[:16]
    return f"{prefix}_{fingerprint}"


class QdrantVectorStore:
    def __init__(
        self,
        client: QdrantClient,
        collection: str,
        dimensions: int,
        embedding_model: str,
        create_payload_indexes: bool = True,
    ) -> None:
        self.client = client
        self.collection = collection
        self.dimensions = dimensions
        self.embedding_model = embedding_model
        self.create_payload_indexes = create_payload_indexes

    def ensure_collection(self) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(
                    size=self.dimensions, distance=models.Distance.COSINE
                ),
            )
        config = self.client.get_collection(self.collection).config.params.vectors
        if (
            not isinstance(config, models.VectorParams)
            or config.size != self.dimensions
            or config.distance != models.Distance.COSINE
        ):
            raise AppError(
                "INDEX_CONFIGURATION_MISMATCH", "Create a new compatible vector index", 409
            )
        if self.create_payload_indexes:
            for field in (
                "user_id",
                "knowledge_base_id",
                "document_id",
                "status",
                "embedding_model",
            ):
                self.client.create_payload_index(
                    self.collection, field, field_schema=models.PayloadSchemaType.KEYWORD, wait=True
                )
            self.client.create_payload_index(
                self.collection,
                "index_version",
                field_schema=models.PayloadSchemaType.INTEGER,
                wait=True,
            )

    def _filter(self, scope: RetrievalScope) -> models.Filter:
        values: dict[str, str | int] = {
            "user_id": str(scope.user_id),
            "knowledge_base_id": str(scope.knowledge_base_id),
            "document_id": str(scope.document_id),
            "index_version": scope.index_version,
            "status": DocumentStatus.READY.value,
            "embedding_model": self.embedding_model,
        }
        return models.Filter(
            must=[
                models.FieldCondition(key=key, match=models.MatchValue(value=value))
                for key, value in values.items()
            ]
        )

    def _validate_vector(self, vector: list[float]) -> None:
        if len(vector) != self.dimensions or not all(math.isfinite(value) for value in vector):
            raise AppError("INVALID_VECTOR", "Vector does not match the index configuration", 502)
        if not any(value != 0 for value in vector):
            raise AppError("INVALID_VECTOR", "Cannot index or search a zero vector", 502)

    def upsert(
        self, scope: RetrievalScope, chunks: tuple[Chunk, ...], vectors: list[list[float]]
    ) -> None:
        if len(chunks) != len(vectors):
            raise AppError("INVALID_EMBEDDINGS", "Chunk and embedding counts differ", 502)
        points: list[models.PointStruct] = []
        for chunk, vector in zip(chunks, vectors, strict=True):
            self._validate_vector(vector)
            points.append(
                models.PointStruct(
                    id=str(chunk.id),
                    vector=vector,
                    payload={
                        "user_id": str(scope.user_id),
                        "knowledge_base_id": str(scope.knowledge_base_id),
                        "document_id": str(scope.document_id),
                        "index_version": scope.index_version,
                        "embedding_model": self.embedding_model,
                        "status": DocumentStatus.READY.value,
                        "chunk_index": chunk.index,
                        "text": chunk.text,
                        "token_count": chunk.token_count,
                        "file_name": chunk.file_name,
                        "page_number": chunk.page_number,
                        "section_heading": chunk.section_heading,
                    },
                )
            )
        self.client.upsert(collection_name=self.collection, points=points, wait=True)

    def search(
        self, scope: RetrievalScope, vector: list[float], limit: int, min_score: float
    ) -> tuple[RetrievedChunk, ...]:
        self._validate_vector(vector)
        result = self.client.query_points(
            collection_name=self.collection,
            query=vector,
            query_filter=self._filter(scope),
            limit=limit,
            score_threshold=min_score,
            with_payload=True,
        )
        hits: list[RetrievedChunk] = []
        for point in result.points:
            payload = point.payload or {}
            # Defense in depth: never let a mis-scoped adapter response reach the prompt.
            expected = {
                "user_id": str(scope.user_id),
                "knowledge_base_id": str(scope.knowledge_base_id),
                "document_id": str(scope.document_id),
                "index_version": scope.index_version,
                "status": DocumentStatus.READY.value,
                "embedding_model": self.embedding_model,
            }
            if any(payload.get(key) != value for key, value in expected.items()):
                raise AppError("RETRIEVAL_SCOPE_MISMATCH", "Retrieved source scope is invalid", 500)
            hits.append(
                RetrievedChunk(
                    chunk=Chunk(
                        id=UUID(str(point.id)),
                        index=int(payload["chunk_index"]),
                        text=str(payload["text"]),
                        token_count=int(payload["token_count"]),
                        file_name=str(payload["file_name"]),
                        page_number=payload.get("page_number"),
                        section_heading=payload.get("section_heading"),
                    ),
                    score=point.score,
                )
            )
        return tuple(hits)
