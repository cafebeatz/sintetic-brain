from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field

def utcnow():
    return datetime.now(timezone.utc)

class Direction(str, Enum):
    bullish = "bullish"
    bearish = "bearish"
    neutral = "neutral"

class Observation(BaseModel):
    cell: str
    asset: str
    direction: Direction = Direction.neutral
    score: float = Field(default=0, ge=-1, le=1)
    confidence: float = Field(default=0, ge=0, le=1)
    explanation: str
    source: str = "derived"
    observed_at: datetime = Field(default_factory=utcnow)
    freshness: str = "unknown"
    evidence: dict = Field(default_factory=dict)

class Opportunity(BaseModel):
    asset: str
    direction: Direction
    score: float
    confidence: float
    risk_level: str
    recommendation: str
    reasons: list[str]
    observations: list[Observation]
    generated_at: datetime = Field(default_factory=utcnow)
    execution_enabled: bool = False

class SharedStudyRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=120)
    finding: str = Field(min_length=5, max_length=4000)
    source: str = Field(min_length=3, max_length=500)
    confidence: float = Field(ge=0, le=1)
    parent_cell: str = Field(default="collective", max_length=80)
    asset: str | None = Field(default=None, max_length=24)

class ContributionRequest(BaseModel):
    amount: float = Field(gt=0, le=1_000_000)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    risk_profile: str = Field(default="moderate", pattern="^(conservative|moderate|aggressive)$")
    candidates: list[str] = Field(default_factory=list)

class AllocationSuggestion(BaseModel):
    asset: str
    weight: float
    amount: float
    rationale: str
