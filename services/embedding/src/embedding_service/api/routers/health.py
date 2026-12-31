from fastapi import APIRouter, status

from embedding_service.api.schemas import HealthResponse

health_route = APIRouter(prefix="/health", tags=["Health"])


@health_route.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=HealthResponse,
    summary="Check embedding service liveness and readiness.",
)
def health_check() -> HealthResponse:
    """Return 200 OK once lifespan initialization has succeeded."""
    return HealthResponse(status="ok")