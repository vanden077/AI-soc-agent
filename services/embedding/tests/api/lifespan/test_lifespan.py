from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import FastAPI, status
from fastapi.testclient import TestClient

from embedding_service.main import lifespan
from embedding_service.settings import Settings


def test_lifespan_startup_and_dev_redirect(
    mock_client: TestClient,
    mock_settings: Settings,
    mock_embedding_engine: MagicMock,
    lifespan_mocks: SimpleNamespace,
) -> None:
    """Verify startup orchestration, warmup dimension probe, and / -> /docs redirect in dev."""
    lifespan_mocks.settings_cls.assert_called_once()
    lifespan_mocks.embedding_manager_cls.assert_called_once_with(
        provider=mock_settings.EMBEDDING_ENGINE,
        model_name=mock_settings.EMBEDDING_MODEL_NAME,
    )
    mock_embedding_engine.embed_query.assert_called_once_with("warmup")

    response = mock_client.get("/")
    assert response.status_code == status.HTTP_307_TEMPORARY_REDIRECT
    assert response.headers["location"] == "/docs"


def test_lifespan_non_dev_does_not_register_root_redirect(
    mock_settings: Settings,
    lifespan_mocks: SimpleNamespace,
) -> None:
    """Ensure root redirect to /docs is not exposed outside development environment."""
    mock_settings.ENV = "production"
    isolated_app = FastAPI(lifespan=lifespan)

    with TestClient(isolated_app, follow_redirects=False) as prod_client:
        response = prod_client.get("/")
        assert response.status_code == status.HTTP_404_NOT_FOUND