from functools import lru_cache
from typing import Any, Dict, List, Generator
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
                model=self._chat_model,
                prompt=prompt,
                stream=False,
            )
            answer = response["response"]
            logger.debug(f"Generated {len(answer)} chars")
            return answer
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise

    def generate_stream(self, prompt: str) -> Generator[str, None, None]:
        """Genera risposta LLM in streaming (token per token)."""
        logger.debug(f"Streaming response (prompt length: {len(prompt)})")
        try:
            for chunk in self._client.generate(
                model=self._chat_model,
                prompt=prompt,
                stream=True,
            ):
                if chunk.get("response"):
                    yield chunk["response"]
        except Exception as e:
            logger.error(f"Stream generation failed: {e}")
            raise

    def warmup(self, model_name: str) -> Dict[str, Any]:
        """
        Carica il modello in RAM con keep_alive=-1 ed esegue un'inferenza reale.

        - Per embedding model: genera embedding di un testo di test
        - Per chat model: usa generate() con un prompt breve (coerente con query)

        Questo garantisce che tutti i path di esecuzione siano "riscaldati".
        """
        import time
        start = time.time()

        try:
            if model_name == self._embedding_model:
                # Embedding model: genera embedding reale
                self._client.embeddings(
                    model=model_name,
                    prompt="This is a warmup test for the embedding model.",
                    keep_alive=-1
                )
            else:
                # Chat model: usa generate() per coerenza con QueryManager
                # che usa self.ollama.generate(prompt) per le risposte
                self._client.generate(
                    model=model_name,
                    prompt="Hello, this is a warmup test. Reply with: OK",
                    keep_alive=-1
                )

            elapsed = time.time() - start
            logger.info(f"Warmup {model_name} completed in {elapsed:.2f}s")
            return {"success": True, "model": model_name, "time_seconds": round(elapsed, 2)}
        except Exception as e:
            logger.error(f"Ollama warmup failed for {model_name}: {e}")
            raise

@lru_cache()
def get_ollama_client() -> OllamaClient:
    """
    Singleton dell'OllamaClient per l'intera app.
    """
    return OllamaClient()
