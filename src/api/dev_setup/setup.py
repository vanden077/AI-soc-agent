from fastapi import FastAPI
from fastapi.responses import RedirectResponse


def configure_dev_helpers(app: FastAPI) -> None:
    """Redirect / to /docs"""

    @app.get("/", include_in_schema=False)
    async def redirect_to_docs() -> RedirectResponse:
        """If env is development, redirect / to Swagger UI."""
        return RedirectResponse(url="/docs")
