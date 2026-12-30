import pytest

from embedding_service.settings import Settings


@pytest.fixture(scope="session")
def _session_settings() -> Settings:
    """Instanciate only once per test session"""
    return Settings(
        ENV="development",
        EMBEDDING_ENGINE="fastembed",
        EMBEDDING_MODEL_NAME="all-MiniLM-L6-v2",
        EMBEDDING_DIMENSION=384,
    )


@pytest.fixture(scope="function")
def mock_settings(_session_settings: Settings) -> Settings:
    """Return an isolated copy of _session_settings for each tests"""
    return _session_settings.model_copy()
