from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from kensai.core.initialize import initialize_services
from kensai.endpoints import v1_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Lifespan context manager to initialize services on startup.
    
    This ensures that all services are properly initialized before handling any requests
    within FastAPI context. Services are cleaned up automatically on shutdown if they implement the
    async context manager protocol. Otherwise they could have problems not being under the same
    loop as FastAPI.
    """
    initialize_services()
    yield


app = FastAPI(
    title="Kensai — Nutrition Label Parser",
    description="Extracts structured nutritional data from product label images using Docling + LLM.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(v1_router, prefix="/v1", tags=["extraction"])


@app.get("/health", tags=["ops"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
