import re
from typing import List, Dict, Any, Optional, Generator
from utils.logger.app_logger import get_logger
from model.ollama_client import get_ollama_client
from model.qdrant_client import get_qdrant_client

logger = get_logger()
TOP_K = 3  # Ridotto da 5 a 3 per velocizzare
CONTEXT_MAX = 2000  # Ridotto da 3000 a 2000

# Cache per i nomi delle collection (evita chiamate ripetute a Qdrant)
_collection_cache: Dict[str, str] = {}


class QueryManager:

    def __init__(self):
        self.qdrant = get_qdrant_client()
        self.ollama = get_ollama_client()

    def _resolve_collection_name(self, db_hash: str) -> str:
        """Risolve il nome della collection con cache."""
        # Check cache first
        if db_hash in _collection_cache:
            return _collection_cache[db_hash]

        cols = self.qdrant.get_collections()
        for col in cols.collections:
            if col.name.startswith(db_hash):
                _collection_cache[db_hash] = col.name  # Cache it
                return col.name
        raise ValueError(f"Nessuna collection trovata con db_hash: {db_hash}")

    @staticmethod
    def invalidate_cache(db_hash: str = None):
        """Invalida la cache (chiamare quando si elimina una collection)."""
        if db_hash:
            _collection_cache.pop(db_hash, None)
        else:
            _collection_cache.clear()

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
        # Costruisce il contesto con i chunk dei documenti
        context_parts = []
        for c in context_chunks:
            filename = c['payload'].get('filename', 'unknown')
            text = c['payload'].get('text', '')
            if text:
                context_parts.append(f"--- {filename} ---\n{text}")

        context = "\n\n".join(context_parts)

        history_text = self._build_history_context(history)
        history_section = f"Conversazione precedente:\n{history_text}\n\n" if history_text else ""

        return f"""Sei un assistente che risponde alle domande usando SOLO le informazioni dai documenti forniti.
Leggi attentamente il contesto e rispondi in modo preciso.
Alla fine della risposta, indica il file sorgente con: SOURCE: nome_file.estensione

{history_section}DOCUMENTI:
{context[:CONTEXT_MAX]}

DOMANDA: {query}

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

        # query_points con query= (lista di float) per qdrant-client 1.17+
        response = self.qdrant.query_points(
            collection_name=collection_name,
            query=question_embedding,
            limit=TOP_K,
            with_payload=True,
        )
        search_results = response.points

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
        # Debug: log primo chunk per verificare payload
        if context_chunks:
            first_payload = context_chunks[0]['payload']
            logger.debug(f"First chunk payload keys: {list(first_payload.keys())}")
            logger.debug(f"First chunk filename: {first_payload.get('filename', 'MISSING')}")
            logger.debug(f"First chunk text preview: {first_payload.get('text', 'MISSING')[:100]}...")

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

    def query_stream(
        self,
        db_hash: str,
        question: str,
        session_id: Optional[str] = None,
        history: Optional[List[Dict]] = None,
    ) -> Generator[str, None, None]:
        """
        Versione streaming della query. Yield token per token.
        Alla fine yield i metadati come JSON.
        """
        import json

        logger.info(f"Stream query su '{db_hash}' [session: {session_id}]: {question[:80]}...")

        collection_name = self._resolve_collection_name(db_hash)
        question_embedding = self.ollama.embed([question])[0]

        # query_points con query= (lista di float) per qdrant-client 1.17+
        response = self.qdrant.query_points(
            collection_name=collection_name,
            query=question_embedding,
            limit=TOP_K,
            with_payload=True,
        )
        search_results = response.points

        if not search_results:
            yield json.dumps({
                "type": "error",
                "message": "Non ho trovato informazioni rilevanti nella collection."
            })
            return

        context_chunks = [
            {"score": round(r.score, 4), "payload": r.payload}
            for r in search_results
        ]

        prompt = self._build_prompt(question, context_chunks, history or [])

        # Stream the answer token by token
        full_answer = ""
        for token in self.ollama.generate_stream(prompt):
            full_answer += token
            yield json.dumps({"type": "token", "content": token})

        # Parse SOURCE dalla risposta completa
        source_filename = "unknown"
        answer_text = full_answer

        match = re.search(
            r'(?:source:|informazione principale:)\s*(\S+\.(?:txt|pdf|docx|md|html|csv|json))',
            full_answer,
            re.IGNORECASE
        )
        if match:
            source_filename = match.group(1).strip()
            answer_text = re.sub(
                r'\n*(?:source:|.*informazione principale:)\s*\S+',
                '',
                full_answer,
                flags=re.IGNORECASE
            ).strip()
        else:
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

        # Yield final metadata
        yield json.dumps({
            "type": "done",
            "source": source_data,
            "session_id": session_id,
        })
