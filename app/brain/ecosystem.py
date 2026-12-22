"""Self-organizing specialist-cell registry backed by persistent collective memory."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
from threading import RLock
from app.services.memory_store import CollectiveMemory

@dataclass
class SharedStudy:
    topic: str
    finding: str
    source: str
    confidence: float
    parent_cell: str = "collective"
    asset: str | None = None
    observed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

@dataclass
class MicrocellProfile:
    cell_id: str
    specialty: str
    mission: str
    parent_cells: list[str]
    evidence_sources: list[str]
    status: str = "researching"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

class CellEcosystem:
    """No sector whitelist or fixed cell-count ceiling; evidence prevents noisy duplication."""
    def __init__(self, seed_cells=None, memory=None):
        self._lock = RLock()
        self.memory = memory or CollectiveMemory()
        for name in seed_cells or []:
            key = self._slug(name)
            self.memory.seed_cell(MicrocellProfile(key, name, f"Analyze {name} evidence", ["root"], []))
        self._cells = {}
        self._reload_cells()

    @staticmethod
    def _slug(value):
        return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:64] or "emerging-specialty"

    def _reload_cells(self):
        self._cells = {}
        for item in self.memory.load_cells():
            self._cells[item["cell_id"]] = MicrocellProfile(**item)

    def share(self, study):
        if not study.topic.strip() or not study.finding.strip() or not study.source.strip():
            raise ValueError("Study requires topic, finding, and source.")
        if not 0 <= study.confidence <= 1:
            raise ValueError("Confidence must be between 0 and 1.")
        with self._lock:
            key = self._slug(study.topic)
            self.memory.save_study(study, key)
            relevant = self.memory.studies_for_topic(key)
            # A validated study is broadcast to every specialist; each delivery is persisted.
            recipients = list(self._cells.keys()) or ["collective"]
            for recipient in recipients:
                self.memory.broadcast_message(
                    study.parent_cell or "collective", recipient, study.topic.strip(),
                    study.finding.strip(), study.observed_at.isoformat())
            if key in self._cells:
                cell = self._cells[key]
                sources = sorted({s["source"] for s in relevant if s["confidence"] >= 0.65})
                cell.evidence_sources = sorted(set(cell.evidence_sources) | set(sources))
                self.memory.save_cell(cell)
                return None
            sources = sorted({s["source"] for s in relevant if s["confidence"] >= 0.65})
            if len(sources) < 2:
                return None
            parents = sorted({s["parent_cell"] for s in relevant if s["confidence"] >= 0.65 and s["parent_cell"]})
            cell = MicrocellProfile(key, study.topic.strip(),
                f"Investigate {study.topic.strip()}, map its connected value chain, test hypotheses, and share evidence with the collective.",
                parents or ["collective"], sources)
            self.memory.save_cell(cell)
            self._cells[key] = cell
            return cell

    def snapshot(self):
        with self._lock:
            self._reload_cells()
            return {
                "cell_count": len(self._cells), "study_count": self.memory.all_studies(),
                "message_count": self.memory.message_count(),
                "messages": self.memory.recent_messages(24),
                "cells": [{"cell_id": c.cell_id, "specialty": c.specialty, "mission": c.mission,
                    "parent_cells": c.parent_cells, "evidence_sources": c.evidence_sources,
                    "status": c.status, "created_at": c.created_at.isoformat(),
                    "studies": self.memory.studies_for_cell(c.cell_id, 12),
                    "study_count": len(self.memory.studies_for_cell(c.cell_id, 100)),
                    "active_asset": next((s.get("asset") for s in reversed(self.memory.studies_for_cell(c.cell_id, 100)) if s.get("asset")), None)} for c in self._cells.values()],
                "reproduction": "emergent_from_shared_studies", "sector_limit": None,
                "validation": "two_independent_sources_with_confidence_at_least_0.65",
                "storage": ("persistent_postgresql_collective_memory" if self.memory.is_postgres else "persistent_sqlite_collective_memory")
            }

ecosystem = CellEcosystem(["market", "flow", "institutional", "fundamental", "macro", "pattern", "risk", "learning"])
