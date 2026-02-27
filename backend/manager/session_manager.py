import uuid
from typing import Dict, List, Any, Optional
from utils.logger.app_logger import get_logger

logger = get_logger()

MAX_HISTORY = 10  # massimo N scambi in memoria


class SessionManager:
    """Gestisce sessioni di chat in memoria."""

    def __init__(self):
        self._sessions: Dict[str, Dict] = {}

    def create_session(self, db_hash: str) -> str:
        """Crea nuova sessione → restituisce session_id."""
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = {
            "db_hash": db_hash,
            "history": [],
        }
        logger.info(f"Session created: '{session_id}' for db_hash '{db_hash}'")
        return session_id

    def get_session(self, session_id: str) -> Optional[Dict]:
        """Recupera sessione esistente."""
        return self._sessions.get(session_id)

    def add_to_history(self, session_id: str, question: str, answer: str):
        """Aggiunge scambio Q/A alla history della sessione."""
        session = self._sessions.get(session_id)
        if not session:
            return
        session["history"].append({
            "role": "user",
            "content": question,
        })
        session["history"].append({
            "role": "assistant",
            "content": answer,
        })
        # Mantieni solo gli ultimi MAX_HISTORY scambi (2 entry per scambio)
        if len(session["history"]) > MAX_HISTORY * 2:
            session["history"] = session["history"][-(MAX_HISTORY * 2):]
        logger.debug(f"Session '{session_id}' history: {len(session['history'])} messages")

    def delete_session(self, session_id: str):
        """Elimina sessione."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            logger.info(f"Session deleted: '{session_id}'")

    def list_sessions(self, db_hash: Optional[str] = None) -> List[Dict]:
        """Lista sessioni attive, opzionalmente filtrate per db_hash."""
        return [
            {
                "session_id": sid,
                "db_hash": s["db_hash"],
                "messages": len(s["history"]),
            }
            for sid, s in self._sessions.items()
            if db_hash is None or s["db_hash"] == db_hash
        ]