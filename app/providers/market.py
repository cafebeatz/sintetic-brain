"""Optional market-data adapter. No synthetic fallback values are generated."""
import logging
from datetime import datetime, timezone
logger = logging.getLogger(__name__)

def get_quote(symbol: str) -> dict:
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="3mo", interval="1d", auto_adjust=True)
        if hist.empty:
            return {"symbol": symbol, "available": False, "source": "yfinance", "freshness": "unavailable"}
        close = hist["Close"].dropna()
        price = float(close.iloc[-1])
        change = float((close.iloc[-1] / close.iloc[-2] - 1) * 100) if len(close) > 1 else 0.0
        returns = close.pct_change().dropna()
        volatility = float(returns.tail(20).std()) if len(returns) >= 2 else None
        volume = hist["Volume"].dropna()
        volume_ratio = None
        if len(volume) >= 21 and float(volume.tail(20).mean()):
            volume_ratio = float(volume.iloc[-1] / volume.tail(20).mean())
        return {"symbol": symbol, "available": True, "price": price, "change_pct": change,
                "volatility": volatility, "volume_ratio": volume_ratio, "history": [float(x) for x in close.tail(60)],
                "source": "yfinance", "freshness": "provider-latest", "retrieved_at": datetime.now(timezone.utc).isoformat()}
    except Exception as exc:
        logger.warning("Market data unavailable for %s: %s", symbol, exc)
        return {"symbol": symbol, "available": False, "source": "yfinance", "freshness": "unavailable", "error": str(exc)}
