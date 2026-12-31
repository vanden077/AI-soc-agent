from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException, status

from embedding_service.api.services import EmbeddingApiService

# ---------------------------------------------------------------------------
# Embed query
# ---------------------------------------------------------------------------
def test_embed_query_success(mock_embedding_engine: MagicMock) -> None:
    """Test embedding single query, should return a float array"""
    service = EmbeddingApiService(embedding_engine=mock_embedding_engine)
    result = service.embed_query("Suspicious PowerShell execution")

    mock_embedding_engine.embed_query.assert_called_once_with(
        "Suspicious PowerShell execution"
    )
    assert result.embedding == [0.1, 0.2, 0.3, 0.4]


def test_embed_query_engine_failure_raises_500(
    mock_embedding_engine: MagicMock,
) -> None:
    """Test embedding single query, should raise an HTTP 500"""
    mock_embedding_engine.embed_query.side_effect = RuntimeError("ONNX runtime crash")
    service = EmbeddingApiService(embedding_engine=mock_embedding_engine)

    with pytest.raises(HTTPException) as exc_info:
        service.embed_query("Suspicious PowerShell execution")

    assert exc_info.value.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR


# ---------------------------------------------------------------------------
# Embed documents
# ---------------------------------------------------------------------------
def test_embed_documents_success(mock_embedding_engine: MagicMock) -> None:
    """Test embedding bulk documents, should return a list of float arrays"""
    service = EmbeddingApiService(embedding_engine=mock_embedding_engine)
    result = service.embed_documents(["doc 1", "doc 2"])

    mock_embedding_engine.embed_documents.assert_called_once_with(["doc 1", "doc 2"])
    assert result.embeddings == [
        [0.1, 0.2, 0.3, 0.4],
        [0.5, 0.6, 0.7, 0.8],
    ]


def test_embed_documents_engine_failure_raises_500(
    mock_embedding_engine: MagicMock,
) -> None:
    """Test embedding bulk documents, should raise an HTTP 500"""
    mock_embedding_engine.embed_documents.side_effect = RuntimeError("Batch crash")
    service = EmbeddingApiService(embedding_engine=mock_embedding_engine)

    with pytest.raises(HTTPException) as exc_info:
        service.embed_documents(["doc 1", "doc 2"])

    assert exc_info.value.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR