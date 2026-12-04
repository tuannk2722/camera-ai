from contextlib import asynccontextmanager
from pathlib import Path
import secrets
import sqlite3
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .jobs import Jobs, Problem
from .sessions import Sessions


class DurationInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    duration_s: Annotated[int, Field(ge=1, le=1800)]

    @field_validator("duration_s", mode="before")
    @classmethod
    def schema_integer(cls, value):
        # JSON Schema considers 1 and 1.0 the same integer, but never accepts true or "1".
        return int(value) if isinstance(value, float) and value.is_integer() else value


class ProbeInput(DurationInput):
    camera_key: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
    duration_s: Annotated[int, Field(ge=1, le=1800)] = 30


class ReplayInput(ProbeInput):
    adapter: Literal["replay"]
    source_ref: Annotated[str, Field(pattern=r"^fixture://[A-Za-z0-9_-]+$", max_length=180)]


class RtspInput(ProbeInput):
    adapter: Literal["rtsp"]
    source_ref: Annotated[str, Field(pattern=r"^secret://[A-Za-z0-9_-]+$", max_length=180)]
    transport: Literal["udp", "tcp"]


def create_app(db_path: Path, token: str, *, secrets_file: Path | None = None) -> FastAPI:
    if not token or not token.isascii() or any(c.isspace() for c in token):
        raise ValueError("Cần token vận hành ASCII hợp lệ.")

    @asynccontextmanager
    async def lifespan(app):
        app.state.jobs = Jobs(db_path, secrets_file=secrets_file)
        try:
            app.state.sessions = Sessions(db_path.with_name("sessions.sqlite3"), app.state.jobs.check_replay)
            try:
                yield
            finally:
                app.state.sessions.close()
        finally:
            await app.state.jobs.close()

    app = FastAPI(lifespan=lifespan, openapi_url=None, redirect_slashes=False)

    def error(status, code):
        return JSONResponse({"type": "about:blank", "title": code, "status": status,
                             "code": code, "request_id": str(uuid4())},
                            status_code=status, media_type="application/problem+json",
                            headers={"WWW-Authenticate": "Bearer"} if status == 401 else None)

    @app.exception_handler(Problem)
    async def problem(request, exc):
        return error(exc.status, exc.code)

    @app.exception_handler(RequestValidationError)
    async def validation(request, exc):
        return error(422, "VALIDATION_FAILED")

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request, exc):
        return error(503, "SERVICE_UNAVAILABLE")

    async def operator(request: Request):
        scheme, _, value = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not secrets.compare_digest(value.encode(), token.encode()):
            raise Problem(401, "UNAUTHENTICATED")
        if "origin" in request.headers:
            raise Problem(403, "FORBIDDEN")

    def canonical_id(value):
        try:
            return str(UUID(value))
        except ValueError:
            raise Problem(404, "NOT_FOUND") from None

    @app.get("/health/live")
    async def live():
        return {"status": "alive"}

    @app.post("/api/v1/probes", status_code=202, dependencies=[Depends(operator)])
    async def start(body: Annotated[ReplayInput | RtspInput, Field(discriminator="adapter")],
                    key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
                    response: Response):
        result = app.state.jobs.start(key, body.model_dump())
        response.headers["Location"] = f"/api/v1/probes/{result['id']}"
        return result

    @app.get("/api/v1/probes/{probe_id}", dependencies=[Depends(operator)])
    async def get(probe_id: str):
        return app.state.jobs.get(canonical_id(probe_id))

    @app.delete("/api/v1/probes/{probe_id}", dependencies=[Depends(operator)])
    async def cancel(probe_id: str):
        return app.state.jobs.finish(canonical_id(probe_id), "OPERATOR_CANCELLED")

    @app.post("/admin/v1/cameras/{camera_key}/sessions", status_code=201, dependencies=[Depends(operator)])
    async def start_session(camera_key: str, body: DurationInput, response: Response,
                            key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)]):
        result = await app.state.sessions.start(camera_key, key, body.duration_s)
        response.headers["Location"] = f"/admin/v1/sessions/{result['id']}"
        return result

    @app.get("/admin/v1/sessions/{session_id}", dependencies=[Depends(operator)])
    async def session_status(session_id: str):
        return app.state.sessions.get(canonical_id(session_id))

    @app.post("/admin/v1/sessions/{session_id}/stop", dependencies=[Depends(operator)])
    async def stop_session(session_id: str):
        return app.state.sessions.stop(canonical_id(session_id))

    return app
