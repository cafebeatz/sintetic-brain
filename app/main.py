from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pathlib import Path
from app.models import ContributionRequest, SharedStudyRequest
from app.brain.engine import analyze_asset, CELL_NAMES
from app.brain.ecosystem import ecosystem, SharedStudy
from app.providers.market import get_quote
from app.services.portfolio import suggest_allocation

app = FastAPI(title="SYNTHETIC-BRAIN", version="0.2.0",
    description="Self-organizing explainable global-market research engine. Recommendation-only; no execution.")
BASE = Path(__file__).resolve().parent.parent

@app.get("/health")
def health():
    return {"status": "ok", "project": "SYNTHETIC-BRAIN", "execution_enabled": False}

@app.get("/api/brain/status")
def brain_status():
    return {"status": "research_mode", "microcells": CELL_NAMES, "ecosystem": ecosystem.snapshot(),
            "autonomy": "self_organizing_research", "execution_enabled": False,
            "notice": "Cells specialize from shared evidence. No orders, broker connections, or money movement are supported."}

@app.post("/api/brain/studies")
def share_study(request: SharedStudyRequest):
    try:
        created = ecosystem.share(SharedStudy(**request.model_dump()))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"accepted": True, "specialization_created": created is not None,
        "specialization": ({"cell_id": created.cell_id, "specialty": created.specialty,
            "mission": created.mission, "parent_cells": created.parent_cells} if created else None),
        "ecosystem": ecosystem.snapshot(),
        "note": "A specialist emerges after two independent sources support the same topic with confidence >= 0.65."}

@app.get("/api/analyze/{symbol}")
def analyze(symbol: str):
    symbol = symbol.strip().upper()
    if not symbol or len(symbol) > 24:
        raise HTTPException(status_code=400, detail="Invalid symbol")
    quote = get_quote(symbol)
    if not quote.get("available"):
        raise HTTPException(status_code=503, detail={"message": "Market data unavailable", "provider": quote.get("source"), "detail": quote.get("error")})
    return analyze_asset(symbol, quote).model_dump(mode="json")

@app.post("/api/portfolio/simulate")
def simulate(request: ContributionRequest):
    return {"mode": "simulation_only", "currency": request.currency.upper(),
            "allocations": [x.model_dump() for x in suggest_allocation(request)],
            "execution_enabled": False}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    path = BASE / "frontend" / "index.html"
    return path.read_text(encoding="utf-8")
