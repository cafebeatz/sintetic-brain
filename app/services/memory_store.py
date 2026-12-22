"""Durable collective memory using PostgreSQL in production and SQLite locally."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote


def _database_url(database_url=None):
    return database_url or os.getenv("DATABASE_URL", "sqlite:///./synthetic_brain.db")


def _is_postgres(url):
    return url.startswith(("postgres://", "postgresql://"))


def database_path(database_url=None):
    url = _database_url(database_url)
    if _is_postgres(url):
        return url
    if not url.startswith("sqlite:///"):
        raise ValueError("DATABASE_URL must use postgresql:// or sqlite:///")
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
    def __init__(self, database_url=None):
        self.url = database_path(database_url)
        self.is_postgres = _is_postgres(self.url)
        if os.getenv("ENVIRONMENT", "").lower() == "production" and not self.is_postgres:
            raise RuntimeError("Production requires an external PostgreSQL DATABASE_URL; local SQLite is not durable on Render Free.")
        self.path = self.url
        self._initialize()

    def _connect(self):
        if self.is_postgres:
            import psycopg
            from psycopg.rows import dict_row
            url = self.url.replace("postgres://", "postgresql://", 1)
            return psycopg.connect(url, row_factory=dict_row, connect_timeout=10)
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

    def _execute(self, db, sql, params=()):
        if self.is_postgres:
            sql = sql.replace("?", "%s")
        return db.execute(sql, params)

    def _initialize(self):
        with self._connection() as db:
            if self.is_postgres:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS shared_studies (
                        id BIGSERIAL PRIMARY KEY,
                        topic_key TEXT NOT NULL, topic TEXT NOT NULL, finding TEXT NOT NULL,
                        source TEXT NOT NULL, confidence DOUBLE PRECISION NOT NULL,
                        parent_cell TEXT NOT NULL, asset TEXT, observed_at TEXT NOT NULL,
                        UNIQUE(topic_key, source)
                    )
                """)
                db.execute("""
                    CREATE TABLE IF NOT EXISTS microcells (
                        cell_id TEXT PRIMARY KEY, specialty TEXT NOT NULL, mission TEXT NOT NULL,
                        parent_cells TEXT NOT NULL, evidence_sources TEXT NOT NULL,
                        status TEXT NOT NULL, created_at TEXT NOT NULL
                    )
                """)
            else:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS shared_studies (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        topic_key TEXT NOT NULL, topic TEXT NOT NULL, finding TEXT NOT NULL,
                        source TEXT NOT NULL, confidence REAL NOT NULL, parent_cell TEXT NOT NULL,
                        asset TEXT, observed_at TEXT NOT NULL, UNIQUE(topic_key, source)
                    )
                """)
                db.execute("""
                    CREATE TABLE IF NOT EXISTS microcells (
                        cell_id TEXT PRIMARY KEY, specialty TEXT NOT NULL, mission TEXT NOT NULL,
                        parent_cells TEXT NOT NULL, evidence_sources TEXT NOT NULL,
                        status TEXT NOT NULL, created_at TEXT NOT NULL
                    )
                """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_studies_topic ON shared_studies(topic_key)")
            if self.is_postgres:
                db.execute("""CREATE TABLE IF NOT EXISTS cell_messages (
                    id BIGSERIAL PRIMARY KEY, sender TEXT NOT NULL, recipient TEXT NOT NULL,
                    topic TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL
                )""")
            else:
                db.execute("""CREATE TABLE IF NOT EXISTS cell_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT NOT NULL,
                    topic TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL
                )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_cell_messages_created ON cell_messages(created_at)")
            if self.is_postgres:
                db.execute("""CREATE TABLE IF NOT EXISTS strategy_experiments (
                    id BIGSERIAL PRIMARY KEY, strategy TEXT NOT NULL, asset TEXT NOT NULL,
                    total_return DOUBLE PRECISION NOT NULL, max_drawdown DOUBLE PRECISION NOT NULL,
                    hit_rate DOUBLE PRECISION NOT NULL, trade_count INTEGER NOT NULL,
                    sample_size INTEGER NOT NULL, tested_at TEXT NOT NULL
                )""")
            else:
                db.execute("""CREATE TABLE IF NOT EXISTS strategy_experiments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, strategy TEXT NOT NULL, asset TEXT NOT NULL,
                    total_return REAL NOT NULL, max_drawdown REAL NOT NULL,
                    hit_rate REAL NOT NULL, trade_count INTEGER NOT NULL,
                    sample_size INTEGER NOT NULL, tested_at TEXT NOT NULL
                )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_experiments_strategy ON strategy_experiments(strategy, tested_at)")
            if self.is_postgres:
                db.execute("""CREATE TABLE IF NOT EXISTS institutional_observations (
                    id BIGSERIAL PRIMARY KEY, asset TEXT NOT NULL, institution TEXT NOT NULL,
                    kind TEXT, shares DOUBLE PRECISION, reported_value DOUBLE PRECISION,
                    report_date TEXT, captured_at TEXT NOT NULL, source TEXT NOT NULL
                )""")
            else:
                db.execute("""CREATE TABLE IF NOT EXISTS institutional_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, asset TEXT NOT NULL, institution TEXT NOT NULL,
                    kind TEXT, shares REAL, reported_value REAL,
                    report_date TEXT, captured_at TEXT NOT NULL, source TEXT NOT NULL
                )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_inst_observation ON institutional_observations(asset,institution,captured_at)")



    def broadcast_message(self, sender, recipient, topic, message, created_at):
        with self._connection() as db:
            self._execute(db, """INSERT INTO cell_messages
                (sender,recipient,topic,message,created_at) VALUES (?,?,?,?,?)""",
                (sender, recipient, topic, message, created_at))

    def recent_messages(self, limit=30):
        with self._connection() as db:
            rows = self._execute(db, """SELECT sender,recipient,topic,message,created_at
                FROM cell_messages ORDER BY id DESC LIMIT ?""", (limit,)).fetchall()
        return [dict(row) for row in rows]

    def message_count(self):
        with self._connection() as db:
            return self._execute(db, "SELECT COUNT(*) AS total FROM cell_messages").fetchone()["total"]

    def seed_cell(self, cell):
        with self._connection() as db:
            self._execute(db, """INSERT INTO microcells
                (cell_id,specialty,mission,parent_cells,evidence_sources,status,created_at)
                VALUES (?,?,?,?,?,?,?) ON CONFLICT(cell_id) DO NOTHING""",
                (cell.cell_id, cell.specialty, cell.mission, json.dumps(cell.parent_cells),
                 json.dumps(cell.evidence_sources), cell.status, cell.created_at.isoformat()))

    def save_study(self, study, topic_key):
        with self._connection() as db:
            self._execute(db, """INSERT INTO shared_studies
                (topic_key,topic,finding,source,confidence,parent_cell,asset,observed_at)
                VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(topic_key,source) DO NOTHING""",
                (topic_key, study.topic.strip(), study.finding.strip(), study.source.strip(),
                 study.confidence, study.parent_cell, study.asset, study.observed_at.isoformat()))

    def studies_for_topic(self, topic_key):
        with self._connection() as db:
            rows = self._execute(db, """SELECT topic,finding,source,confidence,parent_cell,asset,observed_at
                FROM shared_studies WHERE topic_key=? ORDER BY id""", (topic_key,)).fetchall()
        return [dict(row) for row in rows]


    def studies_for_cell(self, cell_id, limit=12):
        with self._connection() as db:
            rows = self._execute(db, """SELECT topic,finding,source,confidence,parent_cell,asset,observed_at
                FROM shared_studies WHERE parent_cell=? ORDER BY id DESC LIMIT ?""",
                (cell_id, limit)).fetchall()
        return [dict(row) for row in rows]

    def all_studies(self):
        with self._connection() as db:
            return self._execute(db, "SELECT COUNT(*) AS total FROM shared_studies").fetchone()["total"]

    def save_cell(self, cell):
        with self._connection() as db:
            self._execute(db, """INSERT INTO microcells
                (cell_id,specialty,mission,parent_cells,evidence_sources,status,created_at)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(cell_id) DO UPDATE SET
                    parent_cells=excluded.parent_cells,
                    evidence_sources=excluded.evidence_sources""",
                (cell.cell_id, cell.specialty, cell.mission, json.dumps(cell.parent_cells),
                 json.dumps(cell.evidence_sources), cell.status, cell.created_at.isoformat()))

    def load_cells(self):
        from datetime import datetime
        with self._connection() as db:
            rows = db.execute("SELECT * FROM microcells ORDER BY created_at").fetchall()
        return [{
            "cell_id": row["cell_id"], "specialty": row["specialty"], "mission": row["mission"],
            "parent_cells": json.loads(row["parent_cells"]),
            "evidence_sources": json.loads(row["evidence_sources"]), "status": row["status"],
            "created_at": datetime.fromisoformat(row["created_at"])
        } for row in rows]


    def save_experiment(self, result):
        with self._connection() as db:
            self._execute(db, """INSERT INTO strategy_experiments
                (strategy,asset,total_return,max_drawdown,hit_rate,trade_count,sample_size,tested_at)
                VALUES (?,?,?,?,?,?,?,?)""",
                (result["strategy"], result["asset"], result["total_return"],
                 result["max_drawdown"], result["hit_rate"], result["trade_count"],
                 result["sample_size"], result["tested_at"]))

    def recent_experiments(self, limit=100):
        with self._connection() as db:
            rows = self._execute(db, """SELECT strategy,asset,total_return,max_drawdown,
                hit_rate,trade_count,sample_size,tested_at FROM strategy_experiments
                ORDER BY id DESC LIMIT ?""", (limit,)).fetchall()
        return [dict(row) for row in rows]

    def experiment_summary(self):
        with self._connection() as db:
            rows = db.execute("""SELECT strategy, COUNT(*) AS assets_tested,
                AVG(total_return) AS avg_return, AVG(max_drawdown) AS avg_drawdown,
                AVG(hit_rate) AS avg_hit_rate, SUM(trade_count) AS trades
                FROM strategy_experiments WHERE id IN
                (SELECT MAX(id) FROM strategy_experiments GROUP BY strategy,asset)
                GROUP BY strategy ORDER BY AVG(total_return) DESC""").fetchall()
        return [dict(row) for row in rows]


    def save_institutional_observations(self, rows):
        with self._connection() as db:
            for row in rows:
                self._execute(db, """INSERT INTO institutional_observations
                    (asset,institution,kind,shares,reported_value,report_date,captured_at,source)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (row["asset"], row["institution"], row.get("kind"), row.get("shares_reported"),
                     row.get("reported_position_value"), row.get("reported_at"),
                     row["captured_at"], row.get("source", "public_holder_snapshot")))

    def institutional_history(self, limit=500):
        with self._connection() as db:
            rows = self._execute(db, """SELECT asset,institution,kind,shares,reported_value,
                report_date,captured_at,source FROM institutional_observations
                ORDER BY captured_at DESC LIMIT ?""", (limit,)).fetchall()
        return [dict(row) for row in rows]
