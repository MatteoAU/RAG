import uuid
import sqlite3
import os
from typing import Dict, List, Optional
from utils.logger.app_logger import get_logger

logger = get_logger()

MAX_HISTORY = 30  # max scambi inviati all'LLM come contesto

_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'sessions.db')


class SessionManager:
    """Gestisce sessioni di chat con persistenza SQLite."""

    def __init__(self, db_path: str = _DB_PATH):
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._db_path = db_path
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    db_hash    TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role       TEXT NOT NULL,
                    content    TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                )
            """)

    def create_session(self, db_hash: str) -> str:
        session_id = str(uuid.uuid4())
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO sessions (session_id, db_hash) VALUES (?, ?)",
                (session_id, db_hash),
            )
        logger.info(f"Session created: '{session_id}' for db_hash '{db_hash}'")
        return session_id

    def get_session(self, session_id: str) -> Optional[Dict]:
        """Recupera sessione con tutta la history (per display e per LLM)."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT session_id, db_hash, created_at FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if not row:
                return None
            messages = conn.execute(
                "SELECT role, content, created_at FROM messages WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        return {
            "db_hash": row["db_hash"],
            "created_at": row["created_at"],
            "history": [
                {"role": m["role"], "content": m["content"], "created_at": m["created_at"]}
                for m in messages
            ],
        }

    def add_to_history(self, session_id: str, question: str, answer: str):
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, "user", question),
            )
            conn.execute(
                "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, "assistant", answer),
            )
        logger.debug(f"Session '{session_id}' history updated")

    def delete_session(self, session_id: str):
        with self._conn() as conn:
            conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        logger.info(f"Session deleted: '{session_id}'")

    def list_sessions(self, db_hash: Optional[str] = None) -> List[Dict]:
        base_query = """
            SELECT s.session_id, s.db_hash, s.created_at, COUNT(m.id) AS messages
            FROM sessions s
            LEFT JOIN messages m ON s.session_id = m.session_id
            {where}
            GROUP BY s.session_id
            ORDER BY s.created_at DESC
        """
        with self._conn() as conn:
            if db_hash:
                rows = conn.execute(
                    base_query.format(where="WHERE s.db_hash = ?"), (db_hash,)
                ).fetchall()
            else:
                rows = conn.execute(base_query.format(where="")).fetchall()
        return [
            {
                "session_id": r["session_id"],
                "db_hash": r["db_hash"],
                "messages": r["messages"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
