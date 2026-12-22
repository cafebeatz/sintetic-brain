from app.models import Opportunity, Observation, Direction
from app.brain import microcells

CELL_NAMES = ["market", "flow", "institutional", "fundamental", "macro", "pattern", "risk", "learning"]

def analyze_asset(asset: str, quote: dict | None = None, disclosures: list[dict] | None = None) -> Opportunity:
    quote = quote or {}
    observations: list[Observation] = [
        microcells.market_cell(asset, quote),
        microcells.flow_cell(asset, quote),
        microcells.institutional_cell(asset, disclosures),
        microcells.fundamental_cell(asset, quote.get("fundamentals")),
        microcells.macro_cell(asset, quote.get("macro")),
        microcells.pattern_cell(asset, quote.get("history")),
        microcells.risk_cell(asset, quote),
        microcells.learning_cell(asset, quote.get("learning")),
    ]
    active = [o for o in observations if o.confidence > 0 and o.cell not in ("risk", "institutional", "fundamental", "macro", "learning")]
    denom = sum(o.confidence for o in active)
    score = sum(o.score * o.confidence for o in active) / denom if denom else 0.0
    confidence = min(1.0, denom / 1.5) if denom else 0.0
    risk = next((o.evidence.get("risk_level") for o in observations if o.cell == "risk"), None)
    risk_level = risk or "unknown"
    if risk_level in ("unknown", "high"):
        recommendation = "watch"
        reasons = ["Risk evidence is missing or elevated; no actionable recommendation."]
    elif confidence < 0.25 or abs(score) < 0.12:
        recommendation = "watch"
        reasons = ["Insufficient independent directional evidence."]
    elif score > 0:
        recommendation = "research_buy_candidate"
        reasons = ["Positive market evidence; validate fundamentals, costs, and portfolio fit."]
    else:
        recommendation = "research_reduce_candidate"
        reasons = ["Negative market evidence; validate thesis and tax/portfolio implications."]
    direction = Direction.bullish if score > 0.08 else Direction.bearish if score < -0.08 else Direction.neutral
    reasons.extend(o.explanation for o in observations if o.confidence > 0)
    return Opportunity(asset=asset, direction=direction, score=round(score, 4),
        confidence=round(confidence, 4), risk_level=risk_level,
        recommendation=recommendation, reasons=reasons, observations=observations)
