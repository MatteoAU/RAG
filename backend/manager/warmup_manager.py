import logging
from typing import Dict, Any
from fastapi import logger

logger = logging.getLogger("RAG")

class WarmupManager:

    def __init__(self, ollama_client, qdrant_client, settings):
        self.ollama = ollama_client
        self.qdrant = qdrant_client
        self.settings = settings
        self._is_warm = False
        self._cached_result: Dict[str, Any] = {}

    def warmup(self) -> Dict[str, Any]:
        """Esegue warmup completo: LLM + embedding model.
        Se già warm, restituisce il risultato cached senza chiamare Ollama."""
        if self._is_warm:
            return self._cached_result

        results = {}

        # Warm up LLM
        try:
            self.ollama.warmup(self.settings.ollama_chat_model)
            results["llm"] = {"model": self.settings.ollama_chat_model, "status": "warm"}
            logger.info(f"LLM warmed up: {self.settings.ollama_chat_model}")
        except Exception as e:
            results["llm"] = {"model": self.settings.ollama_chat_model, "status": "failed", "error": str(e)}
            logger.error(f"LLM warmup failed: {e}")

        # Warm up Embedding model
        try:
            self.ollama.warmup(self.settings.ollama_embedding_model)
            results["embedding"] = {"model": self.settings.ollama_embedding_model, "status": "warm"}
            logger.info(f"Embedding warmed up: {self.settings.ollama_embedding_model}")
        except Exception as e:
            results["embedding"] = {"model": self.settings.ollama_embedding_model, "status": "failed", "error": str(e)}
            logger.error(f"Embedding warmup failed: {e}")

        # Ping Qdrant
        try:
            self.qdrant.get_collections()
            results["qdrant"] = {"status": "reachable"}
            logger.info("Qdrant reachable")
        except Exception as e:
            results["qdrant"] = {"status": "failed", "error": str(e)}
            logger.error(f"Qdrant ping failed: {e}")

        self._is_warm = all(v.get("status") in ("warm", "reachable") for v in results.values())
        self._cached_result = {"is_warm": self._is_warm, "models": results}
        return self._cached_result


    def is_warm(self) -> bool:
        return self._is_warm
