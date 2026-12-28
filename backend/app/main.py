import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from sqlalchemy.exc import SQLAlchemyError

from app.controllers.ashtakavarga.router import router as ashtakavarga_router
from app.controllers.auth.router import router as auth_router
from app.controllers.birthchart.router import router as birthchart_router
from app.controllers.dasha.router import router as dasha_router
from app.controllers.places.router import router as places_router
from app.controllers.profiles.router import router as profiles_router
from app.controllers.reports.router import router as reports_router
from app.services.vedastro_client import (
    AstrologyTimeout,
    AstrologyUnavailable,
    initialize_sdk,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.ayanamsa = initialize_sdk()
    yield


# Interactive API docs are for local development, not the public deployment.
public = os.getenv("ASTRA_HTTPS_ONLY") == "1"
app = FastAPI(
    title="AstroLabs API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if public else "/docs",
    redoc_url=None if public else "/redoc",
    openapi_url=None if public else "/openapi.json",
)
app.include_router(birthchart_router)
app.include_router(ashtakavarga_router)
app.include_router(dasha_router)
app.include_router(auth_router)
app.include_router(places_router)
app.include_router(profiles_router)
app.include_router(reports_router)


@app.exception_handler(AstrologyUnavailable)
async def provider_error(request: Request, exc: AstrologyUnavailable):
    timeout = isinstance(exc, AstrologyTimeout)
    return JSONResponse(
        status_code=504 if timeout else 502,
        content={
            "detail": "Astrology provider timed out."
            if timeout
            else "Astrology provider is unavailable or returned an invalid response."
        },
    )


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    return JSONResponse(
        status_code=503, content={"detail": "Chart database is unavailable."}
    )


@app.get("/")
def hello_world():
    return {"message": "Hello World"}


@app.middleware("http")
async def private_api(request: Request, call_next):
    private = request.url.path.startswith(
        (
            "/api/v1/astrology",
            "/api/v1/auth/",
            "/api/v1/profiles",
            "/api/v1/reports",
            "/api/v1/places",
        )
    )
    if (
        private
        and request.method == "POST"
        and request.headers.get("sec-fetch-site") in {"same-site", "cross-site"}
    ):
        return JSONResponse(
            status_code=403, content={"detail": "Use the ASTRA site for this action."}
        )
    response = await call_next(request)
    if private:
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/api/v1/auth/"):
        return JSONResponse(
            status_code=422,
            content={"detail": "Check the email address and password length."},
        )
    return await request_validation_exception_handler(request, exc)
