"""Root API router."""

from fastapi import APIRouter

from stt.api.health import router as health_router
from stt.transcription.router import router as transcription_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(transcription_router)
