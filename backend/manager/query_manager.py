import re
from typing import List, Dict, Any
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

    def _build_prompt(self, query: str, context_chunks: List[Dict]) -> str:
        context = "\n\n---\n\n".join([
            f"[FILE: {c['payload'].get('filename', 'unknown')}]\n{c['payload'].get('text', '')}"
            for c in context_chunks
        ])

        return f"""Sei un assistente esperto. Rispondi alla domanda basandoti SOLO sul contesto fornito.
Nell'ultima riga scrivi ESATTAMENTE così (nient'altro):
SOURCE: <nome_file>

CONTESTO:
{context[:CONTEXT_MAX]}

DOMANDA:
{query}

RISPOSTA:"""

    async def query(self, db_hash: str, question: str) -> Dict[str, Any]:
        logger.info(f"Query su '{db_hash}': {question[:80]}...")

        collection_name = self._resolve_collection_name(db_hash)
        question_embedding = self.ollama.embed([question])[0]

        search_results = self.qdrant.search(
            collection_name=collection_name,
            query_vector=question_embedding,
            limit=TOP_K,
            with_payload=True,
        )

        if not search_results:
            return {
                "answer": "Non ho trovato informazioni rilevanti nella collection.",
                "source": None,
                "db_hash": db_hash,
                "question": question,
            }

        context_chunks = [
            {"score": round(r.score, 4), "payload": r.payload}
            for r in search_results
        ]

        logger.info(f"Found {len(context_chunks)} relevant chunks (top score: {context_chunks[0]['score']})")

        prompt = self._build_prompt(question, context_chunks)
        answer = self.ollama.generate(prompt)
        logger.info(f"RAW TAIL: {repr(answer[-400:])}")

        # Parsing SOURCE case-insensitive (cattura SOURCE: e "informazione principale:")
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
            logger.debug(f"Parsed source: '{source_filename}'")
        else:
            # Fallback: chunk con score più alto
            logger.warning("SOURCE non trovato nella risposta LLM → uso top chunk")
            best = context_chunks[0]
            source_filename = best["payload"].get("filename", "unknown")
            answer_text = answer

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
        }
