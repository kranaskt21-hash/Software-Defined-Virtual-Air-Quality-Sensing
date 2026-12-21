"""
Gemini-powered prediction endpoints. All require a logged-in user so the
Gemini quota can't be used by anonymous callers.

  POST /api/v1/insights   – full prediction for a coordinate
  POST /api/v1/ask        – ask the AI assistant about that location
  GET  /api/v1/heatmap    – live AQI grid around a coordinate
  GET  /api/v1/geocode    – place-name search
  GET  /api/v1/ai-status  – is Gemini configured? (never reveals the key)
"""

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.routes.auth import get_current_user
from app.services import gemini_service, insight_service
from app.services.environment_service import fetch_grid_aqi, geocode
from app.utils.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


class Coordinate(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    name: str | None = Field(default=None, max_length=120)


class InsightRequest(Coordinate):
    refresh: bool = False


class AskRequest(Coordinate):
    question: str = Field(..., min_length=2, max_length=500)


def _upstream_error(e: Exception) -> HTTPException:
    logger.error(f"upstream data error: {e}")
    return HTTPException(status_code=502, detail="Could not fetch live environmental data — try again shortly.")


@router.post("/insights")
async def insights(req: InsightRequest, _user: dict = Depends(get_current_user)):
    try:
        return await insight_service.get_insight(req.lat, req.lon, req.name, req.refresh)
    except httpx.HTTPError as e:
        raise _upstream_error(e)


@router.post("/ask")
async def ask(req: AskRequest, _user: dict = Depends(get_current_user)):
    try:
        return await insight_service.ask(req.lat, req.lon, req.question.strip(), req.name)
    except gemini_service.GeminiError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except httpx.HTTPError as e:
        raise _upstream_error(e)


@router.get("/heatmap")
async def heatmap(lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180),
                  _user: dict = Depends(get_current_user)):
    try:
        return {"cells": await fetch_grid_aqi(lat, lon), "size": 5, "step_deg": 0.15}
    except httpx.HTTPError as e:
        raise _upstream_error(e)


@router.get("/geocode")
async def geocode_search(q: str = Query(..., min_length=2, max_length=100),
                         _user: dict = Depends(get_current_user)):
    try:
        return {"results": await geocode(q)}
    except httpx.HTTPError as e:
        raise _upstream_error(e)


@router.get("/ai-status")
async def ai_status():
    return {"configured": gemini_service.is_configured(), "model": gemini_service.active_model()}
