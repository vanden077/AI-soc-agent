from unittest.mock import patch

import numpy as np
import pytest
from fastembed import TextEmbedding

from embedding_service.embedding.engine.fastembed.fastembed_engine import (
    FastEmbedEngine,
)
from embedding_service.settings import Settings


def test_fastembed_engine_init(
    embedding_engine: FastEmbedEngine, mock_settings: Settings
) -> None:
    """Test FastEmbed engine initialization and properties."""
    assert embedding_engine.model_name == mock_settings.EMBEDDING_MODEL_NAME
    assert embedding_engine.engine_name == "fastembed"
    assert isinstance(embedding_engine.embedding, TextEmbedding)


def test_fastembed_engine_embed_query(embedding_engine: FastEmbedEngine) -> None:
    """Test FastEmbed single query embedding converts numpy array to list[float]."""
    text_to_embed = "T1059 Command and Scripting Interpreter"
    raw_vector = np.array([0.1, 0.2, 0.3, 0.4], dtype=np.float32)

    with patch.object(
        TextEmbedding, "embed", return_value=iter([raw_vector])
    ) as mock_embed:
        result = embedding_engine.embed_query(text=text_to_embed)

        assert result == raw_vector.tolist()
        assert isinstance(result, list)
        mock_embed.assert_called_once_with([text_to_embed])


def test_fastembed_engine_embed_query_raises_exception(
    embedding_engine: FastEmbedEngine,
) -> None:
    """Test FastEmbed query embedding propagates underlying ONNX exceptions."""
    text_to_embed = "im gonna crash without any reasons"

    with patch.object(
        TextEmbedding,
        "embed",
        side_effect=RuntimeError("ONNX Runtime Execution Failed"),
    ) as mock_embed:
        with pytest.raises(RuntimeError, match="ONNX Runtime Execution Failed"):
            embedding_engine.embed_query(text=text_to_embed)

        mock_embed.assert_called_once_with([text_to_embed])


def test_fastembed_engine_embed_documents(embedding_engine: FastEmbedEngine) -> None:
    """
    GIVEN a list of string payloads (STIX compiled contents)
    WHEN calling embed_documents to leverage bulk SIMD/AVX batching loops
    THEN verify it natively invokes embed on TextEmbedding and converts vectors to lists.
    """
    texts_to_embed = ["malware payload text", "indicator payload text"]
    raw_vectors = [
        np.array([0.1, 0.2], dtype=np.float32),
        np.array([0.3, 0.4], dtype=np.float32),
    ]

    with patch.object(
        TextEmbedding, "embed", return_value=iter(raw_vectors)
    ) as mock_embed:
        result = embedding_engine.embed_documents(texts=texts_to_embed)

        assert result == [vec.tolist() for vec in raw_vectors]
        mock_embed.assert_called_once_with(texts_to_embed)


def test_fastembed_engine_embed_documents_empty_list(
    embedding_engine: FastEmbedEngine,
) -> None:
    """
    GIVEN an empty list of string payloads
    WHEN calling embed_documents
    THEN verify it short-circuits and returns an empty list without invoking ONNX.
    """
    with patch.object(TextEmbedding, "embed") as mock_embed:
        result = embedding_engine.embed_documents(texts=[])

        assert result == []
        mock_embed.assert_not_called()


def test_fastembed_engine_embed_documents_raises_exception(
    embedding_engine: FastEmbedEngine,
) -> None:
    """
    GIVEN a list of string payloads causing an engine exhaustion or failure
    WHEN calling embed_documents and an exception occurs in the native layer
    THEN verify that the exception is bubbled up immediately without being swallowed.
    """
    texts_to_embed = ["malicious chunk 1", "malicious chunk 2"]

    with patch.object(
        TextEmbedding,
        "embed",
        side_effect=RuntimeError("CPU Thread Allocation Failed"),
    ) as mock_embed:
        with pytest.raises(RuntimeError, match="CPU Thread Allocation Failed"):
            embedding_engine.embed_documents(texts=texts_to_embed)

        mock_embed.assert_called_once_with(texts_to_embed)
