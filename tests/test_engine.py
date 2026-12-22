from app.brain.engine import analyze_asset

def test_missing_risk_blocks_actionable_recommendation():
    result = analyze_asset("TEST", {"change_pct": 2})
    assert result.recommendation == "watch"
    assert result.execution_enabled is False

def test_high_risk_blocks_recommendation():
    result = analyze_asset("TEST", {"change_pct": 3, "volatility": 0.08})
    assert result.risk_level == "high"
    assert result.recommendation == "watch"

def test_cells_are_present():
    result = analyze_asset("TEST", {"change_pct": 1, "volatility": 0.01})
    assert len(result.observations) == 8
