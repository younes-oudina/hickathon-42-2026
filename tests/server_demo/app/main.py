"""Egoras API server.  Run:  uvicorn app.main:app --reload   (docs at /docs)"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session

from . import frontend, seed
from .config import settings
from .db import get_engine, init_db
from .routers import admin, core, demogora
from .scoring import get_scorer


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    get_scorer()  # fail fast if EGORAS_SCORER is wrong
    if settings.seed_on_start:
        with Session(get_engine()) as s:
            if seed.is_empty(s):
                seed.seed(s)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Egoras API",
        description="Debate social network where the ranking rewards what bridges and argues, not what inflames.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.include_router(core.router)
    app.include_router(demogora.router)
    app.include_router(admin.router)

    @app.get("/api/health", tags=["meta"])
    def health():
        return {"ok": True, "scorer": getattr(get_scorer(), "name", "")}

    front = Path(settings.frontend_dir) if settings.frontend_dir else None
    if front and (front / "index.html").exists():
        app.include_router(frontend.router)          # /data.js from the database, before the static files
        app.mount("/", StaticFiles(directory=str(front), html=True), name="frontend")
    return app


app = create_app()
