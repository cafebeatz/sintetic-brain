"""FRED macroeconomic series adapter."""
import os
import httpx

BASE = "https://api.stlouisfed.org/fred/series/observations"

def get_series(series_id: str, limit: int = 100) -> dict:
    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        raise RuntimeError("FRED_API_KEY is not configured.")
    response = httpx.get(BASE, params={
        "series_id": series_id, "api_key": api_key, "file_type": "json",
        "sort_order": "desc", "limit": max(1, min(limit, 1000))
    }, timeout=20)
    response.raise_for_status()
    payload = response.json()
    return {
        "series_id": series_id,
        "source": "FRED",
        "observations": payload.get("observations", []),
        "classification": "reported_macro_series",
    }
