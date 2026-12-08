"""Opt-in live PDF-to-answer proof of concept. Provider requests may incur charges."""

import argparse
import asyncio
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from qdrant_client import QdrantClient

from app.ai.chunking.recursive import TokenChunker
from app.ai.parsers.documents import DocumentParser
from app.ai.pipelines.proof_of_concept import ProofOfConceptPipeline
from app.ai.providers.openai import OpenAIEmbeddingProvider, OpenAILLMProvider, create_client
from app.ai.types import RetrievalScope
from app.ai.vector_store.qdrant import QdrantVectorStore, collection_name
from app.core.config import Settings
from app.core.exceptions import AppError


async def run(args: argparse.Namespace) -> None:
    settings = Settings()
    if not args.allow_provider_requests:
        raise AppError(
            "PROVIDER_OPT_IN_REQUIRED",
            "Pass --allow-provider-requests to authorize live requests and possible charges",
        )
    # Fail before indexing or embedding if generation is not configured.
    client = create_client(settings)
    qdrant = None
    try:
        llm = OpenAILLMProvider(settings, client)
        if args.local_vectors:
            qdrant = QdrantClient(path=str(args.local_vectors))
        else:
            qdrant = QdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key.get_secret_value() or None,
                timeout=15,
            )
        store = QdrantVectorStore(
            qdrant,
            collection_name(
                settings.qdrant_collection_name,
                f"{settings.embedding_provider}:"
                f"{settings.openai_base_url or 'default'}:{settings.embedding_model}",
                settings.embedding_dimensions,
                settings.rag_chunk_size,
                settings.rag_chunk_overlap,
            ),
            settings.embedding_dimensions,
            settings.embedding_model,
            create_payload_indexes=not args.local_vectors,
        )
        pipeline = ProofOfConceptPipeline(
            DocumentParser(settings.max_file_size_mb * 1024 * 1024, settings.max_document_pages),
            TokenChunker(
                settings.rag_chunk_size, settings.rag_chunk_overlap, settings.max_document_chunks
            ),
            OpenAIEmbeddingProvider(settings, client),
            llm,
            store,
            settings.rag_top_k,
            settings.rag_max_context_tokens,
        )
        if not args.file.is_file():
            raise AppError("FILE_NOT_FOUND", "Generate or select a sample document first", 404)
        # UUIDs identify a local developer namespace, not authenticated application users.
        # Bound hashing before reading; the parser independently validates the same limit.
        if args.file.stat().st_size > settings.max_file_size_mb * 1024 * 1024:
            raise AppError("FILE_TOO_LARGE", "Document exceeds the file-size limit", 413)
        checksum = hashlib.sha256(args.file.read_bytes()).hexdigest()
        scope = RetrievalScope(
            args.user_id,
            args.knowledge_base_id,
            uuid5(NAMESPACE_URL, f"{args.user_id}/{args.knowledge_base_id}/{checksum}"),
        )
        chunks = await pipeline.ingest(args.file, scope)
        result = await pipeline.answer(args.question, scope)
        print(json.dumps({"indexed_chunks": chunks, **asdict(result)}, default=str, indent=2))
    finally:
        if qdrant is not None:
            qdrant.close()
        await client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--user-id", type=UUID, required=True)
    parser.add_argument("--knowledge-base-id", type=UUID, required=True)
    parser.add_argument(
        "--local-vectors", type=Path, help="Use Qdrant local persistence instead of server"
    )
    parser.add_argument("--allow-provider-requests", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(run(args))
    except AppError as exc:
        print(f"{exc.code}: {exc.message}", file=sys.stderr)
        raise SystemExit(1) from None
    except Exception as exc:
        # Third-party exception strings may expose private provider response data.
        print(
            f"POC_FAILED ({type(exc).__name__}). Check provider and infrastructure configuration.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
