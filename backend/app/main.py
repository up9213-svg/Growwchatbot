"""FastAPI entry point for the Groww MF FAQ assistant."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import chat, health, schemes
from app.config import PROJECT_ROOT, get_settings

FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "Facts-only FAQ assistant for HDFC Mutual Fund schemes. "
        "Grounded in five public Groww pages. No investment advice."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/api", tags=["chat"])
app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(schemes.router, prefix="/api", tags=["schemes"])


@app.get("/api", tags=["meta"])
def api_info() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "docs": "/docs",
        "note": "Facts-only. No investment advice.",
    }


# Single-process demo: when the frontend has been built, serve it (and the API)
# from this one server. In development with no `dist`, API routes still work.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
