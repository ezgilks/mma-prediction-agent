import logging
import traceback
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import models  # registers Fighter + Prediction on Base.metadata before create_all_tables()
from config import get_settings
from database import Base, create_all_tables
from routers import fighters, matchups, predictions

# Wire the app logger into uvicorn's existing log config so all logger.* calls appear.
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    print("▶ startup: creating database tables...", flush=True)
    await create_all_tables()
    print(f"▶ startup: tables ready → {list(Base.metadata.tables.keys())}", flush=True)
    yield
    print("▶ shutdown", flush=True)


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="MMA Prediction Agent",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled exception on %s %s", request.method, request.url)
        logger.error(traceback.format_exc())
        return JSONResponse(
            status_code=500,
            content={"detail": f"{type(exc).__name__}: {exc}"},
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(fighters.router, prefix="/fighters", tags=["fighters"])
    app.include_router(predictions.router, prefix="/predictions", tags=["predictions"])
    app.include_router(matchups.router, prefix="/matchups", tags=["matchups"])

    return app


app = create_app()
