from app.models import ContributionRequest, AllocationSuggestion

def suggest_allocation(request: ContributionRequest) -> list[AllocationSuggestion]:
    """Conservative placeholder: equal-weight watchlist simulation, never a trade."""
    assets = list(dict.fromkeys(request.candidates))[:20]
    if not assets:
        return []
    weight = round(1 / len(assets), 6)
    result = []
    remaining = request.amount
    for index, asset in enumerate(assets):
        amount = round(remaining if index == len(assets)-1 else request.amount * weight, 2)
        remaining = round(remaining - amount, 2)
        result.append(AllocationSuggestion(asset=asset, weight=weight, amount=amount,
            rationale="Illustrative equal-weight simulation only; review risk, fees, taxes, liquidity, and suitability."))
    return result
