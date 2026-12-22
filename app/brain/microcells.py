"""Independent analytical cells. Each emits evidence, never trade orders."""
from app.models import Observation, Direction

def market_cell(asset: str, quote: dict) -> Observation:
    change = float(quote.get("change_pct") or 0)
    score = max(-1.0, min(1.0, change / 5.0))
    return Observation(cell="market", asset=asset, direction=_direction(score),
        score=score, confidence=0.45 if quote.get("price") else 0.0,
        explanation="Short-horizon price change; not a standalone forecast.",
        source=quote.get("source", "market-adapter"), freshness=quote.get("freshness", "unknown"),
        evidence={"price": quote.get("price"), "change_pct": change})

def flow_cell(asset: str, quote: dict) -> Observation:
    volume_ratio = quote.get("volume_ratio")
    if volume_ratio is None:
        return Observation(cell="flow", asset=asset, explanation="Volume baseline unavailable; no flow inference.")
    ratio = float(volume_ratio)
    score = max(-1.0, min(1.0, (ratio - 1.0) / 2.0)) * (1 if quote.get("change_pct", 0) >= 0 else -1)
    return Observation(cell="flow", asset=asset, direction=_direction(score), score=score,
        confidence=0.35, explanation="Volume relative to baseline, interpreted with price direction.",
        evidence={"volume_ratio": ratio})

def institutional_cell(asset: str, disclosures: list[dict] | None = None) -> Observation:
    items = disclosures or []
    if not items:
        return Observation(cell="institutional", asset=asset,
            explanation="No verified institutional disclosure available; absence is not a sell signal.",
            freshness="unavailable", confidence=0)
    return Observation(cell="institutional", asset=asset, explanation=f"{len(items)} dated institutional disclosure(s) available for review; not live flow.",
        confidence=0.2, score=0, source="public-disclosures", freshness="delayed",
        evidence={"disclosures": items[:10]})

def fundamental_cell(asset: str, metrics: dict | None = None) -> Observation:
    metrics = metrics or {}
    if not metrics:
        return Observation(cell="fundamental", asset=asset, explanation="Fundamental dataset unavailable.", confidence=0, freshness="unavailable")
    return Observation(cell="fundamental", asset=asset, explanation="Fundamental metrics loaded; valuation interpretation pending validation.",
        confidence=0.15, score=0, evidence=metrics)

def macro_cell(asset: str, context: dict | None = None) -> Observation:
    context = context or {}
    return Observation(cell="macro", asset=asset, explanation="Macro context is informational until a validated asset mapping exists.",
        confidence=0, score=0, freshness="unavailable" if not context else "reported", evidence=context)

def pattern_cell(asset: str, history: list[float] | None = None) -> Observation:
    values = history or []
    if len(values) < 5:
        return Observation(cell="pattern", asset=asset, explanation="At least five observations required for basic pattern scan.", confidence=0)
    returns = [(values[i] / values[i-1] - 1) for i in range(1, len(values)) if values[i-1]]
    avg = sum(returns) / len(returns)
    score = max(-1.0, min(1.0, avg * 50))
    return Observation(cell="pattern", asset=asset, direction=_direction(score), score=score,
        confidence=min(0.4, len(returns) / 50), explanation="Exploratory average-return pattern; requires out-of-sample validation.",
        evidence={"observations": len(values), "mean_return": avg})

def risk_cell(asset: str, quote: dict) -> Observation:
    volatility = quote.get("volatility")
    if volatility is None:
        return Observation(cell="risk", asset=asset, explanation="Volatility unavailable; risk cannot be cleared.", confidence=0, freshness="unavailable")
    vol = max(0.0, float(volatility))
    level = "high" if vol >= 0.04 else "moderate" if vol >= 0.02 else "lower"
    return Observation(cell="risk", asset=asset, score=0, confidence=0.7,
        explanation=f"Observed volatility proxy: {level}.", evidence={"volatility": vol, "risk_level": level})

def learning_cell(asset: str, history: dict | None = None) -> Observation:
    return Observation(cell="learning", asset=asset, explanation="Learning cell is in observation-only mode until sufficient labeled outcomes exist.",
        confidence=0, freshness="not-trained", evidence={"outcome_count": (history or {}).get("outcome_count", 0)})

def _direction(score: float) -> Direction:
    return Direction.bullish if score > 0.08 else Direction.bearish if score < -0.08 else Direction.neutral
