from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse

from .config import settings
from .logging_config import configure_logging
from .routers import breaches, sync
from .scheduler import shutdown_scheduler, start_scheduler

configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if settings.scheduler_enabled:
        start_scheduler()
    try:
        yield
    finally:
        if settings.scheduler_enabled:
            shutdown_scheduler()


app = FastAPI(
    title="Breach Radar",
    version="1.0.0",
    description=(
        "API que consome o catalogo publico de data breaches da Have I Been Pwned (HIBP) "
        "e expoe consultas com filtros combinaveis."
    ),
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {
            "field": ".".join(str(part) for part in error["loc"][1:]) or error["loc"][0],
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": "Parametros invalidos.", "errors": errors},
    )


app.include_router(sync.router)
app.include_router(breaches.router)


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
