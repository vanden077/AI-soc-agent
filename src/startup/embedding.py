import logging

from embedding_service.embedding import EmbeddingManager
from soc_core.interfaces.embedding import IEmbeddingEngine
from src.constants import Settings

logger = logging.getLogger(__name__)


def init_embedding_engine(settings: Settings) -> IEmbeddingEngine:
    """Setup and init embedding engine"""
    try:
        logger.info(
            "[EMBEDDING STARTUP] Setup and init Embedding engine, could take a while, please be patient..."
        )
        embedding_factory = EmbeddingManager(
            provider=settings.EMBEDDING_ENGINE, model_name=settings.EMBEDDING_MODEL_NAME
        )
        logger.info(
            f"[EMBEDDING STARTUP] Embedding engine {embedding_factory.engine.engine_name}, model {embedding_factory.engine.model_name} is ready."
        )
        return embedding_factory.engine
    except Exception as e:
        logger.error(
            f"[EMBEDDING STARTUP] Embedding engine initialization failed because: {e!s}"
        )
        raise
