# SYNTHETIC-BRAIN

**Global Financial Intelligence and Self-Organizing Collective Learning Engine**

A research and portfolio-intelligence platform for global public markets. Recommendation-only: it does not place orders, connect to broker execution endpoints, or move money.

## Principles
- Evidence before recommendations: every signal carries sources, timestamps, freshness, and an explanation.
- Institutional disclosures are not live flows. SEC Form 13F and fund reports are delayed snapshots.
- No guaranteed returns or claims of certain prediction.
- Models are evaluated with chronological, out-of-sample tests; no future data leakage.
- Capital allocation is simulated and advisory only.
- No fixed sector whitelist: specialist cells emerge from shared research across any discovered sector or value chain.

## Self-organizing microcells
The eight original analytical cells are starting capabilities, not a limit. Cells share source-backed studies; when two independent sources support an emerging topic with confidence >= 0.65, the ecosystem creates a specialist profile. Specialists can discover further topics and spawn additional specializations. Water and AI are initial priorities, while the entire global market remains in scope.

Reproduction creates bounded research profiles, not arbitrary executable code. Cells cannot access secrets, place trades, or move money. The current registry is process-local and resets on restart; persistent collective memory and cross-instance coordination are future work.

## API
- `GET /api/brain/status`: collective and specialist-cell registry.
- `POST /api/brain/studies`: share a sourced study and evaluate whether a new specialist should emerge.
- `GET /api/analyze/{symbol}`: analyze a listed asset.
- `POST /api/portfolio/simulate`: illustrative allocation simulation only.

## Initial stack
- Python 3.11+, FastAPI, Pydantic
- Optional data adapters: Yahoo Finance (`yfinance`), SEC EDGAR, and FRED
- Static responsive dashboard, Docker, Render Blueprint

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`. API docs: `/docs`.

## Safety
Decision-support software, not personalized financial advice. Recommendations are research outputs, not instructions to trade. No broker credentials or execution APIs are supported. See `docs/ARCHITECTURE.md` and `docs/DATA_POLICY.md`.
