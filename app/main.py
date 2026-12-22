from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from app.models import ContributionRequest, SharedStudyRequest
from app.brain.engine import analyze_asset, CELL_NAMES
from app.brain.ecosystem import ecosystem, SharedStudy
from app.providers.market import get_quote, get_fundamentals, get_institutional_radar, RADAR_UNIVERSE, THEMATIC_UNIVERSE, THEMATIC_LABELS
from app.services.portfolio import suggest_allocation
from app.brain.autonomy import start_background_research, run_cycle, status as autonomy_status

app = FastAPI(title="SYNTHETIC-BRAIN", version="0.3.0",
    description="Self-organizing explainable global-market research engine. Recommendation-only; no execution.")
BASE = Path(__file__).resolve().parent.parent

PUBLIC_STRATEGY_FRAMEWORKS = [
    {"name":"Value investing","focus":"valuation, cash flow, balance-sheet strength","type":"fundamental"},
    {"name":"Quality investing","focus":"profitability, return on equity, debt and cash generation","type":"fundamental"},
    {"name":"Growth investing","focus":"revenue and earnings growth, reinvestment and market size","type":"fundamental"},
    {"name":"Momentum","focus":"relative strength and multi-horizon price trends","type":"quantitative"},
    {"name":"Dividend strategy","focus":"dividend yield, payout sustainability and cash flow","type":"income"},
    {"name":"Factor investing","focus":"value, quality, momentum, size and low volatility","type":"quantitative"},
    {"name":"Macro and sector rotation","focus":"rates, inflation, currencies, commodities and sector cycles","type":"macro"},
    {"name":"Institutional ownership research","focus":"reported fund holdings, ownership concentration and filing dates","type":"institutional"},
    {"name":"Risk and portfolio construction","focus":"volatility, liquidity, drawdown, diversification and correlation","type":"risk"},
]

@app.on_event("startup")
def start_autonomous_cells():
    start_background_research()

@app.get("/health")
def health():
    return {"status":"ok","project":"SYNTHETIC-BRAIN","execution_enabled":False}

@app.get("/api/brain/status")
def brain_status():
    return {"status":"research_mode","microcells":CELL_NAMES,"ecosystem":ecosystem.snapshot(),
            "autonomy":"self_organizing_paper_research","autonomous_research":autonomy_status(),"execution_enabled":False,
            "notice":"Cells specialize from shared evidence. No orders, broker connections, or money movement are supported."}



@app.get("/api/brain/experiments")
def brain_experiments():
    return autonomy_status()

@app.post("/api/brain/research/run")
def run_autonomous_research():
    """Trigger one bounded historical paper-research cycle."""
    return run_cycle(max_assets=8)

@app.get("/api/strategies")
def strategies():
    return {"mode":"public_research_frameworks","strategies":PUBLIC_STRATEGY_FRAMEWORKS,
            "notice":"These are public analytical frameworks, not proprietary bank/fund models or guaranteed strategies."}

@app.post("/api/brain/studies")
def share_study(request: SharedStudyRequest):
    try:
        created = ecosystem.share(SharedStudy(**request.model_dump()))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"accepted":True,"specialization_created":created is not None,
        "specialization":({"cell_id":created.cell_id,"specialty":created.specialty,
            "mission":created.mission,"parent_cells":created.parent_cells} if created else None),
        "ecosystem":ecosystem.snapshot(),
        "note":"A specialist emerges after two independent sources support the same topic with confidence >= 0.65."}


def _technical_snapshot(prices):
    values = [float(x) for x in (prices or []) if x is not None and float(x) > 0]
    if len(values) < 30:
        return {"available": False, "notice": "Histórico insuficiente para indicadores técnicos."}
    def sma(n):
        return sum(values[-n:]) / n if len(values) >= n else None
    changes = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = [max(x, 0) for x in changes[-14:]]
    losses = [max(-x, 0) for x in changes[-14:]]
    avg_gain = sum(gains) / max(1, len(gains))
    avg_loss = sum(losses) / max(1, len(losses))
    rsi = 100.0 if avg_loss == 0 else 100 - (100 / (1 + avg_gain / avg_loss))
    mean20 = sma(20)
    std20 = (sum((x - mean20) ** 2 for x in values[-20:]) / 20) ** .5
    upper, lower = mean20 + 2 * std20, mean20 - 2 * std20
    ema12 = values[0]
    ema26 = values[0]
    k12, k26 = 2/13, 2/27
    for value in values[1:]:
        ema12 = value*k12 + ema12*(1-k12)
        ema26 = value*k26 + ema26*(1-k26)
    macd = ema12 - ema26
    signal = macd
    # Signal-line approximation from the recent MACD stream.
    series12, series26 = values[0], values[0]
    macds = []
    for value in values[1:]:
        series12 = value*k12 + series12*(1-k12)
        series26 = value*k26 + series26*(1-k26)
        macds.append(series12-series26)
    if macds:
        signal = sum(macds[-9:]) / min(9, len(macds))
    price = values[-1]
    return {"available": True, "rsi_14": round(rsi, 2),
        "sma_20": round(mean20, 4), "sma_50": round(sma(50), 4) if len(values)>=50 else None,
        "sma_200": round(sma(200), 4) if len(values)>=200 else None,
        "bollinger_20_2": {"middle": round(mean20,4), "upper": round(upper,4), "lower": round(lower,4),
                           "position_pct": round((price-lower)/(upper-lower)*100,2) if upper != lower else None},
        "macd_12_26": round(macd,5), "macd_signal_approx": round(signal,5),
        "macd_bias": "bullish" if macd > signal else "bearish" if macd < signal else "neutral",
        "trend_sma20_50": "bullish" if sma(50) and mean20 > sma(50) else "bearish" if sma(50) and mean20 < sma(50) else "insufficient_history",
        "distance_from_sma20_pct": round((price/mean20-1)*100,2) if mean20 else None,
        "observations": len(values), "method": "Indicadores calculados sobre histórico diário ajustado; não são previsão."}

def _research_asset(symbol: str):
    quote = get_quote(symbol)
    if not quote.get("available"):
        return None
    fundamental = get_fundamentals(symbol)
    quote["fundamentals"] = fundamental.get("metrics", {})
    quote["institutional"] = fundamental.get("holders", {})
    analysis = analyze_asset(symbol, quote, disclosures=[])
    return {"asset":symbol,"analysis":analysis.model_dump(mode="json"),
        "market":{k:quote.get(k) for k in ("price","change_pct","return_1m_pct","return_3m_pct","return_6m_pct","return_1y_pct","volatility","volume_ratio","source","freshness","retrieved_at")},
        "fundamentals":fundamental.get("metrics",{}),"institutional":fundamental.get("holders",{}),
        "technical":_technical_snapshot(quote.get("history",[])),
        "data_quality":{"fundamentals_available":fundamental.get("available",False),
            "institutional_data_available":any(bool(v) for v in (fundamental.get("holders") or {}).values()),
            "market_source":quote.get("source"),"retrieved_at":quote.get("retrieved_at")},
        "frameworks":["value","quality","growth","momentum","dividend","factor","risk"]}

@app.get("/api/analyze/{symbol}")
def analyze(symbol: str):
    symbol=symbol.strip().upper()
    if not symbol or len(symbol)>24:
        raise HTTPException(status_code=400,detail="Invalid symbol")
    result=_research_asset(symbol)
    if result is None:
        raise HTTPException(status_code=503,detail={"message":"Market data unavailable","provider":"yfinance"})
    return result


def _pearson(left, right):
    pairs=[(float(a),float(b)) for a,b in zip(left or [],right or []) if a is not None and b is not None]
    if len(pairs)<30:return None
    xs=[a for a,b in pairs];ys=[b for a,b in pairs]
    mx=sum(xs)/len(xs);my=sum(ys)/len(ys)
    vx=sum((x-mx)**2 for x in xs);vy=sum((y-my)**2 for y in ys)
    if vx<=0 or vy<=0:return None
    return round(sum((x-mx)*(y-my) for x,y in pairs)/(vx*vy)**.5,3)

def _daily_returns(prices):
    vals=[float(x) for x in (prices or []) if x is not None and float(x)>0]
    return [vals[i]/vals[i-1]-1 for i in range(1,len(vals))]

@app.get("/api/opportunities")
def opportunities(limit: int = Query(default=40,ge=1,le=60)):
    """Thematic global radar with B3 cross-market correlation analysis."""
    results=[]; failures=[]
    symbols=RADAR_UNIVERSE[:limit]
    with ThreadPoolExecutor(max_workers=6) as pool:
        scanned=list(pool.map(_research_asset,symbols))
    for symbol,item in zip(symbols,scanned):
        if item is None:
            failures.append(symbol);continue
        a=item["analysis"]
        momentum=item["market"].get("return_3m_pct");vol=item["market"].get("volatility")
        momentum_score=max(-1.0,min(1.0,(momentum or 0)/30.0))
        risk_penalty=min(0.5,(vol or 0)*5) if vol is not None else 0.5
        item["radar_score"]=round((abs(a["score"])*0.45)+(abs(momentum_score)*0.35)+(a["confidence"]*0.20)-risk_penalty,4)
        item["radar_label"]="research_candidate" if a["recommendation"]!="watch" and item["data_quality"]["fundamentals_available"] else "needs_more_evidence"
        item["theme_tags"]=[THEMATIC_LABELS[k] for k,v in THEMATIC_UNIVERSE.items() if symbol in v]
        item["market"]["daily_returns"]=_daily_returns(item.get("_history",[]))
        results.append(item)
    # Correlate daily returns using the overlapping 1-year sample; correlation is descriptive, not causal.
    quote_map={}
    with ThreadPoolExecutor(max_workers=6) as pool:
        quote_rows=list(pool.map(get_quote,symbols))
    for row in quote_rows:
        if row.get("available"):quote_map[row["symbol"]]=_daily_returns(row.get("history",[]))
    matrix=[]
    for symbol,returns in quote_map.items():
        for peer,peer_returns in quote_map.items():
            if symbol>=peer:continue
            n=min(len(returns),len(peer_returns))
            corr=_pearson(returns[-n:],peer_returns[-n:]) if n else None
            if corr is not None and abs(corr)>=0.35:
                matrix.append({"asset":symbol,"peer":peer,"correlation":corr,"observations":n})
    for item in results:
        item["correlations"]=sorted([x for x in matrix if x["asset"]==item["asset"] or x["peer"]==item["asset"]],key=lambda x:abs(x["correlation"]),reverse=True)[:8]
        item.pop("_history",None)
    results.sort(key=lambda x:x["radar_score"],reverse=True)
    return {"generated_at":__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "universe_size":len(RADAR_UNIVERSE),"scanned":len(results),"failed":failures,
        "themes":THEMATIC_LABELS,"correlation_method":"Pearson correlation of overlapping daily returns, up to 1 year; abs(r)>=0.35; descriptive not causal",
        "b3_cross_market_links":[x for x in matrix if x["asset"].endswith(".SA") or x["peer"].endswith(".SA")],
        "coverage":"thematic universe of water, AI cooling, and B3 infrastructure; not all global assets",
        "ranking_method":"transparent evidence, momentum and volatility heuristic; not a return forecast",
        "opportunities":results,"execution_enabled":False,
        "notice":"Public data may be delayed or missing. Correlation does not imply causation; institutional positions are reported snapshots."}


NANOCELL_RADARS = [
    {"id":"nano-inflows","name":"Fluxo institucional","mission":"Mapear posições divulgadas por gestoras, fundos e instituições."},
    {"id":"nano-holdings","name":"Concentração de carteiras","mission":"Encontrar ativos recorrentes entre os principais detentores reportados."},
    {"id":"nano-performance","name":"Desempenho pós-divulgação","mission":"Calcular a variação de preço desde a data reportada da posição."},
    {"id":"nano-duration","name":"Permanência e recorrência","mission":"Acompanhar datas de divulgação ao longo do tempo; não presumir data de compra."},
    {"id":"nano-sectors","name":"Rotação setorial","mission":"Comparar a presença institucional por ativo e setor."}
]

@app.get("/api/institutional/radar")
def institutional_radar(limit: int = Query(default=12, ge=1, le=30)):
    """Research public institutional-holder snapshots; not a live capital-flow feed."""
    symbols = RADAR_UNIVERSE[:limit]
    with ThreadPoolExecutor(max_workers=4) as pool:
        reports = list(pool.map(get_institutional_radar, symbols))
    available = [r for r in reports if r.get("available")]
    all_holders = []
    for report in available:
        for holder in report.get("holders", []):
            all_holders.append({**holder, "asset": report["asset"]})
    institution_assets = {}
    for row in all_holders:
        institution_assets.setdefault(row["institution"], set()).add(row["asset"])
    repeated = [{"institution": name, "assets": sorted(assets), "asset_count": len(assets)}
                for name, assets in institution_assets.items()]
    repeated.sort(key=lambda x: x["asset_count"], reverse=True)
    all_holders.sort(key=lambda x: x.get("estimated_current_position_value") or 0, reverse=True)
    performance = [x for x in all_holders if x.get("price_return_since_report_pct") is not None]
    performance.sort(key=lambda x: x["price_return_since_report_pct"], reverse=True)
    return {
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "universe_size": len(RADAR_UNIVERSE), "scanned": len(reports), "assets_with_disclosures": len(available),
        "nanocells": NANOCELL_RADARS, "institution_count": len(institution_assets),
        "most_repeated_institutions": repeated[:20], "largest_reported_positions": all_holders[:50],
        "best_price_performance_since_report": performance[:30],
        "asset_reports": available, "failed_assets": [r["asset"] for r in reports if not r.get("available")],
        "methodology": "Public holder snapshots supplied by Yahoo Finance; sorted by reported/current estimated position values and price movement since disclosed report date.",
        "important_limitations": [
            "These disclosures are periodic and delayed; they do not show real-time buying or selling.",
            "A reported holding is not proof that the institution bought the asset on the report date.",
            "Position value is not necessarily the original capital invested or cost basis.",
            "A single snapshot cannot reveal holding duration; repeated dated snapshots are needed to estimate persistence.",
            "Asset-price return since disclosure is not the fund's realized return and excludes fees, hedges and other portfolio positions."
        ],
        "execution_enabled": False
    }

@app.post("/api/portfolio/simulate")
def simulate(request: ContributionRequest):
    return {"mode":"simulation_only","currency":request.currency.upper(),
            "allocations":[x.model_dump() for x in suggest_allocation(request)],
            "execution_enabled":False}

@app.get("/",response_class=HTMLResponse)
def dashboard():
    path=BASE/"frontend"/"index.html"
    return path.read_text(encoding="utf-8")
