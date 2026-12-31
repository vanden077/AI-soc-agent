import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from embedding_service.api.routers import embed_route, health_route
from embedding_service.embedding.embedding_manager import EmbeddingManager
from embedding_service.settings.settings import Settings

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(embedding_app: FastAPI):
    """
    If anything crashes here, the pod cannot be healthy — let it crash immediately
    for Kubernetes restart and clear log diagnostics.
    """
    # ==============================================================================
    # PHASE 1: Load and validate environment variables
    # ==============================================================================
    settings = Settings()  # type: ignore[call-arg]

    if settings.ENV == "development":

        @embedding_app.get("/", include_in_schema=False)
        async def redirect_to_docs() -> RedirectResponse:
            return RedirectResponse(url="/docs")

    # ==============================================================================
    # PHASE 2: Initialize embedding engine
    # ==============================================================================
    manager = EmbeddingManager(
        provider=settings.EMBEDDING_ENGINE,
        model_name=settings.EMBEDDING_MODEL_NAME,
    )
    embedding_engine = manager.engine
    dimension = len(embedding_engine.embed_query("warmup"))

    logger.info(
        f"🚀 EMBEDDING SERVICE READY — engine={embedding_engine.engine_name}, model={embedding_engine.model_name}, dimension={dimension}",
    )


    yield {
            "settings": settings,
            "embedding_engine": embedding_engine,
        }

    logger.info("👋 Gracefully closed embedding service... Bye")


app = FastAPI(title="SOC Embedding Service", lifespan=lifespan)
app.include_router(health_route)
app.include_router(embed_route)