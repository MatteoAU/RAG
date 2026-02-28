import re
from typing import List, Dict, Any, Optional
from utils.logger.app_logger import get_logger
from model.ollama_client import get_ollama_client
from model.qdrant_client import get_qdrant_client

logger = get_logger()
TOP_K = 5
CONTEXT_MAX = 3000


class QueryManager:

    def __init__(self):
        self.qdrant = get_qdrant_client()
        self.ollama = get_ollama_client()

    def _resolve_collection_name(self, db_hash: str) -> str:
        cols = self.qdrant.get_collections()
        for col in cols.collections:
            if col.name.startswith(db_hash):
                return col.name
        raise ValueError(f"Nessuna collection trovata con db_hash: {db_hash}")

    def _build_history_context(self, history: List[Dict]) -> str:
        """Converte history in testo da aggiungere al prompt."""
        if not history:
            return ""
        lines = []
        for msg in history:
            role = "Utente" if msg["role"] == "user" else "Assistente"
            lines.append(f"{role}: {msg['content']}")
        return "\n".join(lines)

    def _build_prompt(self, query: str, context_chunks: List[Dict], history: List[Dict]) -> str:
        context = "\n\n---\n\n".join([
            f"[FILE: {c['payload'].get('filename', 'unknown')}]\n{c['payload'].get('text', '')}"
            for c in context_chunks
        ])

        history_text = self._build_history_context(history)
        history_section = f"\nSTORICO CONVERSAZIONE:\n{history_text}\n" if history_text else ""

        return f"""Sei un assistente esperto. Rispondi alla domanda basandoti SOLO sul contesto fornito.
Tieni conto dello storico della conversazione per dare risposte coerenti.
L'ultima riga della risposta deve essere ESATTAMENTE in questo formato:
SOURCE: nome_file.estensione
{history_section}
CONTESTO:
{context[:CONTEXT_MAX]}

DOMANDA:
{query}

RISPOSTA:"""

    async def query(
        self,
        db_hash: str,
        question: str,
        session_id: Optional[str] = None,
        history: Optional[List[Dict]] = None,
    ) -> Dict[str, Any]:
        logger.info(f"Query su '{db_hash}' [session: {session_id}]: {question[:80]}...")

        collection_name = self._resolve_collection_name(db_hash)
        question_embedding = self.ollama.embed([question])[0]

        search_results = self.qdrant.query_points(
            collection_name=collection_name,
            query=question_embedding,
            limit=TOP_K,
            with_payload=True,
        ).points 

        if not search_results:
            return {
                "answer": "Non ho trovato informazioni rilevanti nella collection.",
                "source": None,
                "db_hash": db_hash,
                "question": question,
                "session_id": session_id,
            }

        context_chunks = [
            {"score": round(r.score, 4), "payload": r.payload}
            for r in search_results
        ]

        logger.info(f"Found {len(context_chunks)} chunks (top score: {context_chunks[0]['score']})")

        prompt = self._build_prompt(question, context_chunks, history or [])
        answer = self.ollama.generate(prompt)

        # Parsing SOURCE
        source_filename = "unknown"
        answer_text = answer

        match = re.search(
            r'(?:source:|informazione principale:)\s*(\S+\.(?:txt|pdf|docx|md|html|csv|json))',
            answer,
            re.IGNORECASE
        )
        if match:
            source_filename = match.group(1).strip()
            answer_text = re.sub(
                r'\n*(?:source:|.*informazione principale:)\s*\S+',
                '',
                answer,
                flags=re.IGNORECASE
            ).strip()
        else:
            logger.warning("SOURCE non trovato → uso top chunk")
            source_filename = context_chunks[0]["payload"].get("filename", "unknown")

        source_data = next(
            (
                {
                    "filename": c["payload"].get("filename"),
                    "file_id": c["payload"].get("file_id"),
                    "score": c["score"],
                }
                for c in context_chunks
                if c["payload"].get("filename") == source_filename
            ),
            {"filename": source_filename, "file_id": "unknown", "score": None},
        )

        logger.info(f"Answer generated ({len(answer_text)} chars) from '{source_filename}'")

        return {
            "answer": answer_text,
            "source": source_data,
            "db_hash": db_hash,
            "question": question,
            "session_id": session_id,
        }
