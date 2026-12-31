import logging
from typing import Any

from fastapi import HTTPException, status

from embedding_service.api.schemas import (
    EmbedDocumentsResponse,
    EmbedQueryResponse,
)
from soc_core.interfaces.embedding import IEmbeddingEngine

logger = logging.getLogger(__name__)


class EmbeddingApiService:
    """Application service delegating vector generation to the active embedding engine."""

    def __init__(self, embedding_engine: IEmbeddingEngine[Any]) -> None:
        self._engine = embedding_engine

    def embed_query(self, text: str) -> EmbedQueryResponse:
        """Generate a single query embedding vector."""
        try:
            vector = self._engine.embed_query(text)
        except Exception as exc:
            logger.exception("[EMBEDDING SERVICE] Failed to embed query.")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Embedding engine failed to process query.",
            ) from exc

        return EmbedQueryResponse(embedding=vector)

    def embed_documents(self, texts: list[str]) -> EmbedDocumentsResponse:
        """Generate batch document embedding vectors."""
        try:
            vectors = self._engine.embed_documents(texts)
        except Exception as exc:
            logger.exception("[EMBEDDING SERVICE] Failed to embed documents batch.")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Embedding engine failed to process documents.",
            ) from exc

        return EmbedDocumentsResponse(embeddings=vectors)