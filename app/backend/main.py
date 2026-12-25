"""ASGI entry point. Run with: uvicorn app.backend.main:app --reload."""

from app.backend.api import app

__all__ = ["app"]
