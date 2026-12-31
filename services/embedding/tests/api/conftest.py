from collections.abc import Generator
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from embedding_service.main import app
from embedding_service.settings import Settings
from soc_core.interfaces.embedding import IEmbeddingEngine


@pytest.fixture(scope="function")
def mock_embedding_engine(mocker) -> MagicMock:
    """Isolated interface-bound mock for IEmbeddingEngine."""
    engine = mocker.MagicMock(spec=IEmbeddingEngine)
    engine.engine_name = "fastembed"
    engine.model_name = "all-MiniLM-L6-v2"
    engine.embed_query.return_value = [0.1, 0.2, 0.3, 0.4]
    engine.embed_documents.return_value = [
        [0.1, 0.2, 0.3, 0.4],
        [0.5, 0.6, 0.7, 0.8],
    ]
    return engine


@pytest.fixture(scope="function")
def lifespan_mocks(
    mocker,
    mock_settings: Settings,
    mock_embedding_engine: MagicMock,
) -> SimpleNamespace:
    """Centralized startup boundary mocks for lifespan tests."""
    mock_manager = mocker.MagicMock()
    mock_manager.engine = mock_embedding_engine

    return SimpleNamespace(
        settings_cls=mocker.patch(
            "embedding_service.main.Settings", return_value=mock_settings
        ),
        embedding_manager_cls=mocker.patch(
            "embedding_service.main.EmbeddingManager", return_value=mock_manager
        ),
    )


@pytest.fixture(scope="function")
def mock_client(lifespan_mocks: SimpleNamespace) -> Generator[TestClient]:
    """
    Isolated HTTP TestClient executing FastAPI lifespan with mocked startup boundaries.
    """
    with TestClient(app, follow_redirects=False) as client:
        yield client