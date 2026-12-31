import logging

from fastapi import APIRouter, Request, status

from embedding_service.api.schemas import (
    EmbedDocumentsRequest,
    EmbedDocumentsResponse,
    EmbedQueryRequest,
    EmbedQueryResponse,
)
from embedding_service.api.services import EmbeddingApiService

logger = logging.getLogger(__name__)

embed_route = APIRouter(prefix="/embed", tags=["Embedding"])


@embed_route.post(
    "/query",
    status_code=status.HTTP_200_OK,
    response_model=EmbedQueryResponse,
    summary="Embed a single query string into a dense vector.",
)
def embed_query(
    request: Request,
    payload: EmbedQueryRequest,
) -> EmbedQueryResponse:
    """Vectorize a single search query."""
    service = EmbeddingApiService(embedding_engine=request.state.embedding_engine)
    return service.embed_query(text=payload.text)


@embed_route.post(
    "/documents",
    status_code=status.HTTP_200_OK,
    response_model=EmbedDocumentsResponse,
    summary="Embed a batch of documents into dense vectors.",
)
def embed_documents(
    request: Request,
    payload: EmbedDocumentsRequest,
) -> EmbedDocumentsResponse:
    """Vectorize multiple documents in bulk."""
    logger.info(
        f"[EMBED ROUTER] Received batch embedding request for {len(payload.texts)} document(s)."
    )
    service = EmbeddingApiService(embedding_engine=request.state.embedding_engine)
    return service.embed_documents(texts=payload.texts)