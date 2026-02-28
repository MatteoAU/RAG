from functools import lru_cache
from typing import Any, Dict, List
import ollama
from ollama import Client
from utils.config.settings import get_settings
from utils.logger.app_logger import get_logger

logger = get_logger()
settings = get_settings()

class OllamaClient:
    """
    Wrapper unico per interagire con Ollama:
    - embeddings (per il vector store)
    - chat (per il RAG)
    """

    def __init__(self) -> None:
        self._client: Client = Client(host=settings.ollama_base_url)
        self._embedding_model: str = settings.ollama_embedding_model
        self._chat_model: str = settings.ollama_chat_model

        logger.info(
            "Initialized Ollama client",
            extra={
                "base_url": settings.ollama_base_url,
                "embedding_model": self._embedding_model,
                "chat_model": self._chat_model,
            },
        )

    # ---------- Embeddings ----------

    def embed(self, texts: List[str]) -> List[List[float]]:
        """Genera embedding per una lista di stringhe."""
        if not texts:
            return []

        logger.debug(f"Requesting embeddings for {len(texts)} texts")

        try:
            embeddings = []
            for text in texts:
                response = self._client.embeddings(
                    model=self._embedding_model,
                    prompt=text,
                )
                embedding = response["embedding"]
                embeddings.append(embedding)
                logger.debug(f"Got embedding of length {len(embedding)}")

            return embeddings

        except Exception as e:
            logger.error(f"Embedding failed: {e}")
            raise

    # ---------- Chat / LLM ----------

    def chat(self, messages: List[dict], stream: bool = False):
        """
        Wrapper su /api/chat di Ollama.
        messages: lista di dict tipo:
        { "role": "user" | "assistant" | "system", "content": "..." }
        """
        logger.debug(f"Sending chat with {len(messages)} messages, stream={stream}")

        return ollama.chat(
            model=self._chat_model,
            messages=messages,
            stream=stream,
            client=self._client,
        )
    
    def generate(self, prompt: str) -> str:
        """Genera risposta LLM da prompt."""
        logger.debug(f"Generating response (prompt length: {len(prompt)})")
        try:
            response = self._client.generate(
                model=self._chat_model,  # ← era _embedding_model, corretto!
                prompt=prompt,
                stream=False,
            )
            answer = response["response"]
            logger.debug(f"Generated {len(answer)} chars")
            return answer
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise

    def warmup(self, model_name: str) -> Dict[str, Any]:
        """Carica il modello in RAM con keep_alive=-1."""
        try:
            # Chat models → usa chat()
            # Embedding models → usa embeddings()
            if model_name == self._embedding_model:
                self._client.embeddings(
                    model=model_name,
                    prompt="warmup",  # ← testo dummy
                    keep_alive=-1
                )
            else:
                self._client.chat(
                    model=model_name,
                    messages=[],
                    keep_alive=-1
                )
            return {"success": True, "model": model_name}
        except Exception as e:
            logger.error(f"Ollama warmup failed: {e}")
            raise

@lru_cache()
def get_ollama_client() -> OllamaClient:
    """
    Singleton dell'OllamaClient per l'intera app.
    """
    return OllamaClient()
