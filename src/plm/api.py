"""CPU-only HTTP API and viewer host."""

from __future__ import annotations

from collections.abc import Mapping
from functools import cache

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from plm.viewer.export import STATIC_DIR, build_site_data, load_examples
from plm.viewer.profile import ProfileService
from plm.viewer.structure import Structure


class ProfileRequest(BaseModel):
    sequence: str = Field(min_length=1, max_length=1022)
    step: int


def create_app(service: ProfileService, examples: Mapping[str, Structure] | None = None) -> FastAPI:
    app = FastAPI(title="aminoscope", description="Mutation-sensitivity profiles by checkpoint")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/checkpoints")
    def checkpoints() -> list[dict]:
        return service.checkpoints()

    @app.post("/api/profile")
    def profile(request: ProfileRequest) -> dict[str, list[float]]:
        try:
            return service.profile(request.sequence.upper(), request.step)
        except KeyError as error:
            raise HTTPException(status_code=404, detail=str(error.args[0])) from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @cache
    def site_data() -> dict:
        return build_site_data(service, examples if examples is not None else load_examples())

    @app.get("/data.json")
    def data() -> dict:
        """Viewer payload, computed on first request and then cached."""
        return site_data()

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="viewer")
    return app
