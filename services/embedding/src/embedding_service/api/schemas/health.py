from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Service health status for Kubernetes probes."""

    status: Literal["ok", "ko"] = Field(description="Service readiness status.")