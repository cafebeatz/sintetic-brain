"""Market research adapter using public Yahoo Finance data."""
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Thematic global universe: water infrastructure, AI/data-center cooling and B3 beneficiaries.
THEMATIC_UNIVERSE = {
    "water_global": ["XYL","ECL","AWK","WTRG","CWT","PNR","VMI","TTEK","FIW","PHO","CGW"],
    "ai_cooling_global": ["VRT","MOD","JCI","CARR","TT","ETN","NVT","DELL","SMCI","EQIX","DLR","ANET","NVDA","MSFT"],
    "b3_water": ["SBSP3.SA","CSMG3.SA","SAPR11.SA","SAPR4.SA"],
    "b3_power_infrastructure": ["WEGE3.SA","TAEE11.SA","ELET3.SA","EGIE3.SA","ENEV3.SA","AURE3.SA","EQTL3.SA"],
    "b3_industrial_infrastructure": ["PRIO3.SA","PETR4.SA","VALE3.SA","SUZB3.SA","RAIL3.SA","VBBR3.SA"]
}
THEMATIC_LABELS = {
    "water_global": "Água global",
    "ai_cooling_global": "Resfriamento e infraestrutura de IA",
    "b3_water": "B3 · Saneamento e água",
    "b3_power_infrastructure": "B3 · Energia e infraestrutura",
    "b3_industrial_infrastructure": "B3 · Indústria e infraestrutura"
}
RADAR_UNIVERSE = list(dict.fromkeys(symbol for group in THEMATIC_UNIVERSE.values() for symbol in group))


def _safe_float(value):
    try:
        if value is None:
            return None
        result = float(value)
        return result if result == result and abs(result) != float("inf") else None
    except (TypeError, ValueError):
        return None

def get_quote(symbol: str) -> dict:
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="1y", interval="1d", auto_adjust=True)
        if hist.empty:
            return {"symbol": symbol, "available": False, "source": "yfinance", "freshness": "unavailable"}
        close = hist["Close"].dropna()
        price = _safe_float(close.iloc[-1])
        previous = _safe_float(close.iloc[-2]) if len(close) > 1 else None
        change = ((price / previous) - 1) * 100 if price and previous else None
        returns = close.pct_change().dropna()
        volatility = _safe_float(returns.tail(20).std()) if len(returns) >= 2 else None
        volume = hist["Volume"].dropna()
        volume_ratio = None
        if len(volume) >= 21 and _safe_float(volume.tail(20).mean()):
            volume_ratio = _safe_float(volume.iloc[-1] / volume.tail(20).mean())
        def total_return(days):
            if len(close) <= days:
                return None
            base = _safe_float(close.iloc[-days-1])
            return ((price / base) - 1) * 100 if base else None
        return {"symbol": symbol, "available": True, "price": price, "change_pct": change,
                "return_1m_pct": total_return(21), "return_3m_pct": total_return(63),
                "return_6m_pct": total_return(126), "return_1y_pct": total_return(252),
                "volatility": volatility, "volume_ratio": volume_ratio,
                "history": [_safe_float(x) for x in close.tail(260)],
                "source": "yfinance", "freshness": "provider-latest",
                "retrieved_at": datetime.now(timezone.utc).isoformat()}
    except Exception as exc:
        logger.warning("Market data unavailable for %s: %s", symbol, exc)
        return {"symbol": symbol, "available": False, "source": "yfinance", "freshness": "unavailable", "error": str(exc)}

def get_fundamentals(symbol: str) -> dict:
    """Public provider snapshot. Fields stay null when the provider does not report them."""
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        info = ticker.get_info() or {}
        dividends = ticker.dividends
        annual_dividend = None
        dividend_yield = _safe_float(info.get("dividendYield"))
        if dividends is not None and not dividends.empty:
            annual_dividend = _safe_float(dividends.tail(4).sum())
        holders = {}
        for key, field in (("major_holders", "major"), ("institutional_holders", "institutional"),
                           ("mutualfund_holders", "funds")):
            try:
                frame = getattr(ticker, key)
                holders[field] = frame.head(10).fillna("").to_dict(orient="records") if frame is not None and not frame.empty else []
            except Exception:
                holders[field] = []
        fields = {
            "name": info.get("longName") or info.get("shortName"),
            "currency": info.get("currency"), "exchange": info.get("exchange"),
            "country": info.get("country"), "sector": info.get("sector"),
            "industry": info.get("industry"), "website": info.get("website"),
            "market_cap": info.get("marketCap"), "enterprise_value": info.get("enterpriseValue"),
            "trailing_pe": _safe_float(info.get("trailingPE")), "forward_pe": _safe_float(info.get("forwardPE")),
            "price_to_book": _safe_float(info.get("priceToBook")), "price_to_sales": _safe_float(info.get("priceToSalesTrailing12Months")),
            "dividend_yield": dividend_yield, "annual_dividend_per_share": annual_dividend,
            "payout_ratio": _safe_float(info.get("payoutRatio")), "beta": _safe_float(info.get("beta")),
            "profit_margin": _safe_float(info.get("profitMargins")), "operating_margin": _safe_float(info.get("operatingMargins")),
            "return_on_equity": _safe_float(info.get("returnOnEquity")), "revenue_growth": _safe_float(info.get("revenueGrowth")),
            "earnings_growth": _safe_float(info.get("earningsGrowth")), "debt_to_equity": _safe_float(info.get("debtToEquity")),
            "current_ratio": _safe_float(info.get("currentRatio")), "free_cash_flow": _safe_float(info.get("freeCashflow")),
            "operating_cash_flow": _safe_float(info.get("operatingCashflow")),
            "shares_outstanding": info.get("sharesOutstanding"), "float_shares": info.get("floatShares"),
            "held_percent_institutions": _safe_float(info.get("heldPercentInstitutions")),
            "held_percent_insiders": _safe_float(info.get("heldPercentInsiders")),
            "short_percent_of_float": _safe_float(info.get("shortPercentOfFloat")),
            "target_mean_price": _safe_float(info.get("targetMeanPrice")),
            "analyst_recommendation": info.get("recommendationKey"),
            "analyst_count": info.get("numberOfAnalystOpinions"),
            "fifty_two_week_low": _safe_float(info.get("fiftyTwoWeekLow")),
            "fifty_two_week_high": _safe_float(info.get("fiftyTwoWeekHigh")),
            "website": info.get("website")
        }
        return {"available": bool(info), "metrics": fields, "holders": holders,
                "source": "yfinance", "freshness": "provider-latest",
                "retrieved_at": datetime.now(timezone.utc).isoformat()}
    except Exception as exc:
        logger.warning("Fundamental data unavailable for %s: %s", symbol, exc)
        return {"available": False, "metrics": {}, "holders": {}, "source": "yfinance",
                "freshness": "unavailable", "error": str(exc)}


def get_institutional_radar(symbol: str) -> dict:
    """Publicly reported institutional/fund holdings snapshots, not real-time trade flow."""
    from datetime import date
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="5y", interval="1d", auto_adjust=True)
        current_price = _safe_float(hist["Close"].dropna().iloc[-1]) if not hist.empty else None
        rows = []
        errors = []
        for attr, kind in (("institutional_holders", "institution"), ("mutualfund_holders", "fund")):
            try:
                frame = getattr(ticker, attr)
                if frame is None or frame.empty:
                    continue
                for record in frame.head(15).fillna("").to_dict(orient="records"):
                    holder = str(record.get("Holder") or record.get("holder") or "Institution not identified")
                    shares = _safe_float(record.get("Shares") or record.get("shares"))
                    reported = record.get("Date Reported") or record.get("dateReported") or record.get("Date")
                    report_date = None
                    if reported:
                        try:
                            report_date = str(reported)[:10]
                        except Exception:
                            pass
                    position_value = _safe_float(record.get("Value") or record.get("value"))
                    if position_value is None and shares is not None and current_price is not None:
                        position_value = shares * current_price
                    price_return = None
                    if report_date and not hist.empty:
                        try:
                            import pandas as pd
                            cutoff = pd.Timestamp(report_date)
                            if cutoff.tzinfo is None and hist.index.tz is not None:
                                cutoff = cutoff.tz_localize(hist.index.tz)
                            eligible = hist.loc[hist.index >= cutoff, "Close"].dropna()
                            if len(eligible) and current_price is not None:
                                base = _safe_float(eligible.iloc[0])
                                if base:
                                    price_return = (current_price / base - 1) * 100
                        except Exception:
                            pass
                    age_days = None
                    if report_date:
                        try:
                            age_days = (date.today() - date.fromisoformat(report_date)).days
                        except Exception:
                            pass
                    rows.append({
                        "institution": holder, "kind": kind, "shares_reported": shares,
                        "reported_position_value": _safe_float(record.get("Value") or record.get("value")),
                        "estimated_current_position_value": position_value,
                        "reported_at": report_date, "days_since_report": age_days,
                        "price_return_since_report_pct": price_return,
                        "holding_duration": "unknown_from_single_snapshot",
                        "ownership_pct": _safe_float(record.get("% Out") or record.get("pctHeld")),
                        "source": "yfinance_public_holder_snapshot"
                    })
            except Exception as exc:
                errors.append(f"{kind}: {str(exc)[:160]}")
        rows.sort(key=lambda x: x.get("estimated_current_position_value") or 0, reverse=True)
        return {"available": bool(rows), "asset": symbol, "current_price": current_price,
                "holders": rows, "institution_count": len({x["institution"] for x in rows}),
                "source": "Yahoo Finance public holder tables", "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "limitations": [
                    "Snapshots are delayed regulatory/provider disclosures, not live orders.",
                    "Reported position value is not necessarily the original amount invested.",
                    "Estimated current value uses reported shares multiplied by latest price when reported value is unavailable.",
                    "A single snapshot cannot establish when a position was opened or the true holding duration.",
                    "Price return since report date is an asset-price proxy, not the institution's realized return."
                ], "errors": errors}
    except Exception as exc:
        logger.warning("Institutional radar unavailable for %s: %s", symbol, exc)
        return {"available": False, "asset": symbol, "holders": [], "source": "yfinance_public_holder_snapshot",
                "error": str(exc), "limitations": ["Public holder data unavailable for this asset."]}
