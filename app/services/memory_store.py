"""SQLite-backed collective memory for shared studies and specialist profiles."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote


def database_path(database_url: str | None = None) -> str:
    url = database_url or os.getenv("DATABASE_URL", "sqlite:///./synthetic_brain.db")
    if not url.startswith("sqlite:///"):
        raise ValueError("This build currently supports SQLite DATABASE_URL values only.")
    raw = unquote(url[len("sqlite:///"):])
    if raw.startswith("/"):
        path = "/" + raw.lstrip("/")
    else:
        path = raw or "./synthetic_brain.db"
    if path != ":memory:":
        Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        path = str(Path(path).expanduser().resolve())
    return path


class CollectiveMemory:
    def __init__(self, database_url: str | None = None):
        self.path = database_path(database_url)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=30000")
        if self.path != ":memory:":
            connection.execute("PRAGMA journal_mode=WAL")
        return connection

    @contextmanager
    def _connection(self):
        db = self._connect()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _initialize(self):
        with self._connection() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS shared_studies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic_key TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    finding TEXT NOT NULL,
                    source TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    parent_cell TEXT NOT NULL,
                    asset TEXT,
                    observed_at TEXT NOT NULL,
                    UNIQUE(topic_key, source)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS microcells (
                    cell_id TEXT PRIMARY KEY,
                    specialty TEXT NOT NULL,
                    mission TEXT NOT NULL,
                    parent_cells TEXT NOT NULL,
                    evidence_sources TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_studies_topic ON shared_studies(topic_key)")

    def seed_cell(self, cell):
        import json
        with self._connection() as db:
            db.execute("""INSERT OR IGNORE INTO microcells
                (cell_id,specialty,mission,parent_cells,evidence_sources,status,created_at)
                VALUES (?,?,?,?,?,?,?)""",
                (cell.cell_id, cell.specialty, cell.mission, json.dumps(cell.parent_cells),
                 json.dumps(cell.evidence_sources), cell.status, cell.created_at.isoformat()))

    def save_study(self, study, topic_key: str):
        with self._connection() as db:
            db.execute("""INSERT OR IGNORE INTO shared_studies
                (topic_key,topic,finding,source,confidence,parent_cell,asset,observed_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                (topic_key, study.topic.strip(), study.finding.strip(), study.source.strip(),
                 study.confidence, study.parent_cell, study.asset, study.observed_at.isoformat()))

    def studies_for_topic(self, topic_key: str):
        with self._connection() as db:
            rows = db.execute("""SELECT topic,finding,source,confidence,parent_cell,asset,observed_at
                FROM shared_studies WHERE topic_key=? ORDER BY id""", (topic_key,)).fetchall()
        return [dict(row) for row in rows]

    def all_studies(self):
        with self._connection() as db:
            return db.execute("SELECT COUNT(*) FROM shared_studies").fetchone()[0]

    def save_cell(self, cell):
        import json
        with self._connection() as db:
            db.execute("""INSERT INTO microcells
                (cell_id,specialty,mission,parent_cells,evidence_sources,status,created_at)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(cell_id) DO UPDATE SET
                    parent_cells=excluded.parent_cells,
                    evidence_sources=excluded.evidence_sources""",
                (cell.cell_id, cell.specialty, cell.mission, json.dumps(cell.parent_cells),
                 json.dumps(cell.evidence_sources), cell.status, cell.created_at.isoformat()))

    def load_cells(self):
        import json
        from datetime import datetime
        with self._connection() as db:
            rows = db.execute("SELECT * FROM microcells ORDER BY created_at").fetchall()
        return [{
            "cell_id": row["cell_id"], "specialty": row["specialty"], "mission": row["mission"],
            "parent_cells": json.loads(row["parent_cells"]),
            "evidence_sources": json.loads(row["evidence_sources"]), "status": row["status"],
            "created_at": datetime.fromisoformat(row["created_at"])
        } for row in rows]
