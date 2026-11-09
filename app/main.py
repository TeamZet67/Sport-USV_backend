"""FastAPI application entry point."""

from fastapi import FastAPI

from app.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    """Report that the service is running."""
    return {"status": "ok"}
