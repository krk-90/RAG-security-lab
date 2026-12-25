"""ASGI entry point. Run with: uvicorn app.backend.main:app --reload."""

from pathlib import Path

from app.backend.api import app
from fastapi.staticfiles import StaticFiles

frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

__all__ = ["app"]
