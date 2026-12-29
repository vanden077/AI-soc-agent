from fastapi import status
from fastapi.testclient import TestClient


def test_redirect_to_docs_when_env_is_development(mock_client: TestClient) -> None:
    """Ensures that the root URL redirects to /docs when running in dev mode."""
    response = mock_client.get("/")
    assert response.status_code == status.HTTP_307_TEMPORARY_REDIRECT
    assert response.headers["location"] == "/docs"
