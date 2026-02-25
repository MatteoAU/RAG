from functools import lru_cache
from qdrant_client import QdrantClient
from backend.utils.config.settings import get_settings
from backend.utils.logger.app_logger import get_logger

logger = get_logger()
settings = get_settings()

@lru_cache()
def get_qdrant_client() -> QdrantClient:
    logger.info(f"Initializing Qdrant client - {settings.qdrant_host}:{settings.qdrant_port}")

    client = QdrantClient(
        host=settings.qdrant_host,
        port=settings.qdrant_port,
        timeout=30.0,
    )

    # Test
    try:
        collections = client.get_collections()  # ← questo invece di get_liveness()
        logger.info(f"Qdrant health OK - {len(collections.collections)} collections")
    except Exception as e:
        logger.error(f"Qdrant connection failed: {e}")
        raise

    return client
