from types import SimpleNamespace

import pytest

from embedding_service.embedding.embedding_manager import EmbeddingManager
from embedding_service.embedding.provider.embedding_provider import EmbeddingProvider
from soc_core.interfaces.embedding import IEmbeddingEngine

from .conftest import DummyEmbeddingEngine


def test_init_resolves_registered_provider_and_exposes_engine(
    mocker,
    dummy_embedding_engine_cls: type[DummyEmbeddingEngine],
) -> None:
    """Nominal: resolves a valid provider from _ENGINE_REGISTRY and instantiates its engine."""
    mocker.patch.dict(
        EmbeddingManager._ENGINE_REGISTRY,
        {EmbeddingProvider.FASTEMBED: "fake.module.DummyEmbeddingEngine"},
        clear=True,
    )
    mocker.patch(
        "embedding_service.embedding.embedding_manager.importlib.import_module",
        return_value=SimpleNamespace(DummyEmbeddingEngine=dummy_embedding_engine_cls),
    )

    manager = EmbeddingManager(
        provider=EmbeddingProvider.FASTEMBED.value,
        model_name="BAAI/bge-small-en-v1.5",
    )

    assert isinstance(manager.engine, IEmbeddingEngine)
    assert isinstance(manager.engine, dummy_embedding_engine_cls)
    assert manager.engine.model_name == "BAAI/bge-small-en-v1.5"
    assert manager.engine.engine_name == "Dummy"


@pytest.mark.parametrize(
    ("provider", "dotted_path"),
    list(EmbeddingManager._ENGINE_REGISTRY.items()),
)
def test_engine_registry_paths_are_importable_and_valid(
    provider: EmbeddingProvider,
    dotted_path: str,
) -> None:
    """Contract: every path registered in _ENGINE_REGISTRY resolves to a valid IEmbeddingEngine subclass."""
    engine_cls = EmbeddingManager._load_engine_class(dotted_path)

    assert isinstance(engine_cls, type)
    assert issubclass(engine_cls, IEmbeddingEngine)


def test_init_raises_value_error_on_unsupported_provider() -> None:
    """Error: unknown provider string raises ValueError listing available engines."""
    with pytest.raises(ValueError, match="Engine 'unknown_provider' not supported"):
        EmbeddingManager(
            provider="unknown_provider",
            model_name="BAAI/bge-small-en-v1.5",
        )


def test_init_raises_not_implemented_error_when_provider_unregistered(mocker) -> None:
    """Error: valid enum member missing from _ENGINE_REGISTRY raises NotImplementedError."""
    mocker.patch.dict(EmbeddingManager._ENGINE_REGISTRY, {}, clear=True)

    with pytest.raises(
        NotImplementedError,
        match="is listed but not yet implemented",
    ):
        EmbeddingManager(
            provider=EmbeddingProvider.FASTEMBED.value,
            model_name="BAAI/bge-small-en-v1.5",
        )
