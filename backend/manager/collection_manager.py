import secrets
import httpx
from typing import List, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams
from model.qdrant_client import get_qdrant_client
from model.ollama_client import get_ollama_client
from utils.logger.app_logger import get_logger

logger = get_logger()

class CollectionManager:
    """Gestisce creazione, lista, eliminazione collections."""

    def __init__(self):
        self.qdrant = get_qdrant_client()
        self.ollama = get_ollama_client()

    def create_collection(self, collection_name: str) -> Dict[str, Any]:
        """Crea collection con db_hash + dim automatica."""
        logger.info(f"Creating collection '{collection_name}'")
        
        # db_hash univoco
        db_hash = secrets.token_hex(8)  # 16 chars
        full_name = f"{db_hash}_{collection_name.lower().replace(' ', '_')}"

        # Dim embedding
        try:
            test_emb = self.ollama.embed(["test"])[0]
            dim = len(test_emb)
            logger.info(f"Embedding dim: {dim}")
        except Exception as e:
            logger.error(f"Embedding test failed: {e}")
            raise ValueError("Cannot detect embedding dimension")

        # Crea
        self.qdrant.create_collection(
            collection_name=full_name,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )
        
        logger.info(f"Created '{full_name}' (dim: {dim})")
        return {
            "success": True,
            "db_hash": db_hash,
            "collection_name": collection_name,
            "full_name": full_name,
            "vector_size": dim,
        }

    def list_collections(self) -> List[Dict[str, Any]]:
        try:
            qdrant_url = f"http://{self.qdrant._client._host}:{self.qdrant._client._port}"            
            response = self.qdrant.get_collections()
            result = []
            
            for col in response.collections:
                name = col.name
                db_hash = name[:16] if len(name) >= 16 and '_' in name else "unknown"
                display_name = name.split('_', 1)[1] if '_' in name else name

                vectors_count = 0
                points_count = 0
                try:
                    r = httpx.get(f"{qdrant_url}/collections/{name}")
                    if r.status_code == 200:
                        info = r.json().get("result", {})
                        # vectors_count = info.get("vectors_count", 0) or 0
                        points_count = info.get("points_count", 0) or 0
                except Exception as ex:
                    logger.error(f"HTTP call failed for {name}: {ex}")

                result.append({
                    "db_hash": db_hash,
                    "full_name": name,
                    "display_name": display_name,
                    # "vectors_count": vectors_count,
                    "points_count": points_count,
                })
            
            logger.info(f"Listed {len(result)} collections")
            return result
            
        except Exception as e:
            logger.error(f"List collections failed: {e}")
            raise


    def delete_collection(self, db_hash: str) -> Dict[str, Any]:
        """Elimina collection by db_hash."""
        try:
            all_cols = self.qdrant.get_collections()
            target = None
            
            for col in all_cols.collections:
                if col.name.startswith(db_hash):
                    target = col.name
                    break
            
            if not target:
                raise ValueError(f"Collection '{db_hash}' not found")
            
            self.qdrant.delete_collection(target)
            logger.info(f"Deleted '{target}'")

            # Invalida la cache del QueryManager (import lazy per evitare circular import)
            from manager.query_manager import QueryManager
            QueryManager.invalidate_cache(db_hash)

            return {
                "success": True,
                "db_hash": db_hash,
                "message": f"Deleted '{target}'",
            }
        except Exception as e:
            logger.error(f"Delete failed: {e}")
            raise

    def get_collection_info(self, db_hash: str) -> Dict[str, Any]:
        try:
            # Trova collection
            response = self.qdrant.get_collections()
            target_name = None
            
            for col in response.collections:
                if col.name.startswith(db_hash):
                    target_name = col.name
                    break
            
            if not target_name:
                raise ValueError(f"Collection '{db_hash}' not found")
            
            # Get dettagli
            info = self.qdrant.get_collection(target_name)
            
            return {
                "db_hash": db_hash,
                "full_name": target_name,
                "vectors_config": {
                    "size": info.config.params.vectors.size,
                    "distance": str(info.config.params.vectors.distance),
                },
                "vectors_count": getattr(info, 'vectors_count', 0),
                "points_count": getattr(info, 'points_count', 0),
            }
        except Exception as e:
            logger.error(f"Info failed: {e}")
            raise
        
    def collection_exists_by_display_name(self, display_name: str) -> bool:
        """Check se collection con nome display esiste."""
        try:
            cols = self.list_collections()
            return any(col["display_name"] == display_name.lower() for col in cols)
        except Exception:
            return False


