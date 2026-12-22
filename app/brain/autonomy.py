"""Autonomous, persistent paper-research cycles for the self-organizing cell ecosystem.

All strategy experiments are historical simulations. This module never places orders.
"""
from datetime import datetime, timezone
from threading import Event, Lock, Thread
import logging
import math
import time

from app.brain.ecosystem import ecosystem, MicrocellProfile
from app.providers.market import RADAR_UNIVERSE, get_quote

log = logging.getLogger(__name__)
_state_lock = Lock()
_cycle_lock = Lock()
_state = {"running": False, "last_cycle": None, "last_error": None, "assets_tested": 0,
          "experiments": 0, "new_cells": 0, "mode": "paper_research_only"}
_stop = Event()
_thread = None


def _returns(prices, strategy):
    values = [float(x) for x in prices if x is not None and float(x) > 0]
    if len(values) < 65:
        return None
    daily, positions = [], []
    for i in range(1, len(values)):
        r = values[i] / values[i - 1] - 1
        if strategy == "momentum_20":
            pos = 1 if i >= 20 and values[i - 1] / values[i - 21] - 1 > 0 else 0
        elif strategy == "trend_sma_20_50":
            if i < 50:
                pos = 0
            else:
                fast = sum(values[i - 20:i]) / 20
                slow = sum(values[i - 50:i]) / 50
                pos = 1 if fast > slow else 0
        else:  # Contrarian entry after a sharp five-session decline.
            pos = 1 if i >= 5 and values[i - 1] / values[i - 6] - 1 <= -0.04 else 0
        daily.append(pos * r)
        positions.append(pos)
    active = [daily[i] for i, p in enumerate(positions) if p]
    if len(active) < 3:
        return None
    equity, peak, max_dd, wins = 1.0, 1.0, 0.0, 0
    for r in daily:
        equity *= 1 + r
        peak = max(peak, equity)
        max_dd = min(max_dd, equity / peak - 1)
        if r > 0:
            wins += 1
    return {"total_return": round((equity - 1) * 100, 4),
            "max_drawdown": round(max_dd * 100, 4),
            "hit_rate": round(wins / len(active), 4),
            "trade_count": sum(1 for i,p in enumerate(positions) if p and (i == 0 or not positions[i-1])),
            "sample_size": len(values)}


def run_cycle(max_assets=8):
    if not _cycle_lock.acquire(blocking=False):
        return {"status": "already_running", **_state}
    try:
        with _state_lock:
            _state["running"] = True
            _state["last_error"] = None
        symbols = RADAR_UNIVERSE[:max_assets]
        strategies = ("momentum_20", "trend_sma_20_50", "mean_reversion_5d")
        tested = experiments = 0
        now = datetime.now(timezone.utc).isoformat()
        for symbol in symbols:
            quote = get_quote(symbol)
            history = quote.get("history") if quote.get("available") else None
            if not history:
                continue
            tested += 1
            for strategy in strategies:
                result = _returns(history, strategy)
                if result is None:
                    continue
                record = {"strategy": strategy, "asset": symbol, **result, "tested_at": now}
                ecosystem.memory.save_experiment(record)
                experiments += 1
        summaries = ecosystem.memory.experiment_summary()
        new_cells = 0
        # Reproduce only after a strategy has been tested on >=3 different assets,
        # with positive average historical return and controlled drawdown.
        for summary in summaries:
            strategy = summary["strategy"]
            if (summary["assets_tested"] < 3 or summary["avg_return"] is None
                    or summary["avg_return"] <= 0 or (summary["avg_drawdown"] or -100) < -25):
                continue
            cell_id = "strategy-" + strategy
            existing = {c["cell_id"] for c in ecosystem.memory.load_cells()}
            parents = ["market", "learning"]
            profile = MicrocellProfile(
                cell_id=cell_id,
                specialty="Strategy lab · " + strategy.replace("_", " "),
                mission=("Re-test " + strategy + " across assets and market regimes; compare returns, "
                         "drawdowns and robustness before sharing new conclusions."),
                parent_cells=parents,
                evidence_sources=["historical_backtest:" + strategy],
                status="paper_testing",
            )
            if cell_id not in existing:
                ecosystem.memory.save_cell(profile)
                new_cells += 1
            ecosystem.memory.broadcast_message(
                cell_id, "collective", "strategy_validation",
                f"{strategy}: {summary['assets_tested']} assets; average historical return "
                f"{summary['avg_return']:.2f}%; average max drawdown {summary['avg_drawdown']:.2f}%. "
                "Paper-test result only; not a forecast.", now)
        # Every experiment is broadcast as a durable research memory to the collective.
        for record in ecosystem.memory.recent_experiments(min(24, experiments)):
            ecosystem.memory.broadcast_message(
                "strategy-lab", "collective", record["strategy"],
                f"{record['asset']}: retorno histórico {record['total_return']:.2f}%, "
                f"drawdown {record['max_drawdown']:.2f}%, acerto {record['hit_rate']:.0%}. "
                "Simulação histórica; não é previsão.", record["tested_at"])
        with _state_lock:
            _state.update({"running": False, "last_cycle": now, "assets_tested": tested,
                           "experiments": experiments, "new_cells": new_cells, "last_error": None})
        return {"status": "completed", **_state, "strategy_summary": summaries}
    except Exception as exc:
        log.exception("Autonomous research cycle failed")
        with _state_lock:
            _state.update({"running": False, "last_error": str(exc)[:300]})
        return {"status": "error", **_state}
    finally:
        _cycle_lock.release()


def status():
    with _state_lock:
        return {**_state, "strategy_summary": ecosystem.memory.experiment_summary(),
                "recent_experiments": ecosystem.memory.recent_experiments(18)}


def _loop():
    while not _stop.is_set():
        run_cycle(max_assets=8)
        _stop.wait(1800)


def start_background_research():
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = Thread(target=_loop, name="synthetic-brain-research", daemon=True)
    _thread.start()
