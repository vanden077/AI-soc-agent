from unittest.mock import patch

import pytest
from fastembed import TextEmbedding

from embedding_service.embedding.engine.fastembed.fastembed_engine import (
    FastEmbedEngine,
)
from embedding_service.settings import Settings


@pytest.fixture
def embedding_engine(mock_settings: Settings) -> FastEmbedEngine:
    """Initialize FastEmbed engine by mocking its internal ONNX model initialization."""
    with patch.object(TextEmbedding, "__init__", return_value=None):
        return FastEmbedEngine(model_name=mock_settings.EMBEDDING_MODEL_NAME)
