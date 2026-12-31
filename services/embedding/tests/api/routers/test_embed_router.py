from unittest.mock import MagicMock

from fastapi import status
from fastapi.testclient import TestClient

# ---------------------------------------------------------------------------
# Embed query
# ---------------------------------------------------------------------------
def test_post_embed_query_success(
    mock_client: TestClient,
    mock_embedding_engine: MagicMock,
) -> None:
    """Test embed query, should return HTTP 200 and a float array as json."""
    mock_embedding_engine.embed_query.reset_mock()

    response = mock_client.post(
        "/embed/query",
        json={"text": "Suspicious PowerShell execution"},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"embedding": [0.1, 0.2, 0.3, 0.4]}
    mock_embedding_engine.embed_query.assert_called_once_with(
        "Suspicious PowerShell execution"
    )


def test_post_embed_query_empty_text_returns_422(mock_client: TestClient) -> None:
    """Test empty embed query, should return HTTP 422 error."""
    response = mock_client.post("/embed/query", json={"text": ""})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_post_embed_query_engine_error_returns_500(
    mock_client: TestClient,
    mock_embedding_engine: MagicMock,
) -> None:
    """Test embed query internal failure, should return HTTP 500 error."""
    mock_embedding_engine.embed_query.side_effect = RuntimeError("Engine failure")

    response = mock_client.post("/embed/query", json={"text": "test"})
    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR


# ---------------------------------------------------------------------------
# Embed documents
# ---------------------------------------------------------------------------
def test_post_embed_documents_success(
    mock_client: TestClient,
    mock_embedding_engine: MagicMock,
) -> None:
    """Test bulk embed documents, should return HTTP 200 and a list of float arrays as json."""
    response = mock_client.post(
        "/embed/documents",
        json={"texts": ["T1059.001 PowerShell", "T1003 OS Credential Dumping"]},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "embeddings": [
            [0.1, 0.2, 0.3, 0.4],
            [0.5, 0.6, 0.7, 0.8],
        ]
    }
    mock_embedding_engine.embed_documents.assert_called_once_with(
        ["T1059.001 PowerShell", "T1003 OS Credential Dumping"]
    )


def test_post_embed_documents_empty_list_returns_422(mock_client: TestClient) -> None:
    """Test empty bulk embed documents, should return HTTP 422 error."""
    response = mock_client.post("/embed/documents", json={"texts": []})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_post_embed_documents_engine_error_returns_500(
    mock_client: TestClient,
    mock_embedding_engine: MagicMock,
) -> None:
    """Test bulk embed documents internal failure, should return HTTP 500 error."""
    mock_embedding_engine.embed_documents.side_effect = RuntimeError("Batch failure")

    response = mock_client.post("/embed/documents", json={"texts": ["doc 1"]})
    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR