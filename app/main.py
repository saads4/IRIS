"""FastAPI application."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session

from app.api import automator, chat, market, strategy, tearsheet
from app.automation import service
from app.config import settings
from app.db import engine, init_db
from app.utils.logger import get_logger

log = get_logger(__name__)

VERSION = "0.3.0"


def _sync_deployments() -> None:
    with Session(engine) as session:
        service.sync_all(session)


async def _automation_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(_sync_deployments)
        except Exception as e:
            log.error(f"[Automator] Scheduled sync failed: {e}", exc_info=True)
        await asyncio.sleep(settings.automation_sync_minutes * 60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    task = asyncio.create_task(_automation_loop()) if settings.automation_sync_minutes > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(
    title="IRIS — Intelligent Reasoning & Inferential Simulator",
    description="Agentic AI Backtesting Tool",
    version=VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def readable_validation_error(_: Request, exc: RequestValidationError):
    """Turn Pydantic's error list into one sentence the UI can show."""
    parts = []
    for err in exc.errors():
        field = ".".join(str(p) for p in err["loc"] if p != "body")
        message = err["msg"].removeprefix("Value error, ")
        parts.append(f"{field}: {message}" if field else message)
    return JSONResponse(status_code=422, content={"detail": "; ".join(parts)})


app.include_router(strategy.router, prefix="/api", tags=["Strategy"])
app.include_router(tearsheet.router, prefix="/api", tags=["Tearsheet"])
app.include_router(automator.router, prefix="/api", tags=["Automation"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(market.router, prefix="/api", tags=["Market"])


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "version": VERSION}


if __name__ == "__main__":
    import uvicorn

    # IRIS has no login, so it only listens on this machine by default.
    uvicorn.run("app.main:app", host="127.0.0.1", port=settings.port, reload=True)
