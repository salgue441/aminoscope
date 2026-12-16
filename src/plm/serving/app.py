"""Private model service.

Only what needs PyTorch lives here: listing checkpoints and computing mutation-sensitivity
profiles. The public API, structures, caching and limits belong to the Go gateway, which is
the only client of these ``/internal`` routes.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from plm.serving.profile import ProfileService


class ProfileRequest(BaseModel):
    sequence: str = Field(min_length=1, max_length=1022)
    step: int


def create_app(service: ProfileService) -> FastAPI:
    app = FastAPI(
        title="aminoscope",
        description="Private model service behind the Go gateway",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.get("/internal/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/internal/checkpoints")
    def checkpoints() -> list[dict]:
        return service.checkpoints()

    @app.post("/internal/profile")
    def profile(request: ProfileRequest) -> dict[str, list[float]]:
        try:
            return service.profile(request.sequence.upper(), request.step)
        except KeyError as error:
            raise HTTPException(status_code=404, detail=str(error.args[0])) from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    return app
