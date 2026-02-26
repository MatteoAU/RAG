from typing import List, Dict, Any
from pathlib import Path
import zipfile
import tempfile
import io
import uuid
from qdrant_client.http.models import Filter, FieldCondition, MatchValue, PointStruct
from model.qdrant_client import get_qdrant_client
from model.ollama_client import get_ollama_client
from model.document_loader import DocumentLoader
from utils.logger.app_logger import get_logger

logger = get_logger()

class DocumentManager:

    def __init__(self):
        self.qdrant = get_qdrant_client()
        self.ollama = get_ollama_client()
        self.loader = DocumentLoader()

    def _resolve_collection_name(self, db_hash: str) -> str:
        cols = self.qdrant.get_collections()
        for col in cols.collections:
            if col.name.startswith(db_hash):
                return col.name
        raise ValueError(f"Nessuna collection trovata con db_hash: {db_hash}")

    async def _process_file(self, file_content: bytes, filename: str, db_hash: str, file_id: str, collection_name: str) -> Dict[str, Any]:
        """Parsing → chunk → embed → upsert."""
        chunks = await self.loader.load_documents(file_content, filename)
        if not chunks:
            logger.warning(f"Nessun chunk estratto da '{filename}'")
            return {"filename": filename, "file_id": file_id, "chunks": 0, "success": False}

        logger.info(f"'{filename}' → {len(chunks)} chunks")

        texts = [c.text for c in chunks]
        embeddings = self.ollama.embed(texts)

        points = [
            PointStruct(
                id=str(uuid.uuid4()),
                vector=emb,
                payload={
                    **chunk.metadata,
                    "text": chunk.text,
                    "db_hash": db_hash,
                    "filename": filename,
                    "file_id": file_id,
                    "chunk_index": i,
                }
            )
            for i, (chunk, emb) in enumerate(zip(chunks, embeddings))
        ]

        self.qdrant.upsert(collection_name, points)
        return {"filename": filename, "file_id": file_id, "chunks": len(points), "success": True}

    async def upload_file(self, file_content: bytes, filename: str, db_hash: str) -> Dict[str, Any]:
        logger.info(f"Uploading '{filename}' → '{db_hash}'")
        collection_name = self._resolve_collection_name(db_hash)
        file_id = str(uuid.uuid4())
        result = await self._process_file(file_content, filename, db_hash, file_id, collection_name)
        logger.info(f"Stored {result['chunks']} vectors in '{collection_name}'")
        return {
            "success": True,
            "filename": filename,
            "file_id": file_id,
            "chunks_created": result["chunks"],
            "db_hash": db_hash,
        }

    async def upload_zip(self, zip_content: bytes, db_hash: str) -> Dict[str, Any]:
        logger.info(f"Uploading ZIP → '{db_hash}'")
        collection_name = self._resolve_collection_name(db_hash)
        results = []
        with zipfile.ZipFile(io.BytesIO(zip_content), "r") as zf:
            for name in zf.namelist():
                if Path(name).suffix.lower() in {".txt", ".md", ".pdf", ".docx"}:
                    data = zf.read(name)
                    file_id = str(uuid.uuid4())
                    res = await self._process_file(data, name, db_hash, file_id, collection_name)
                    results.append(res)
        return {
            "success": True,
            "files_processed": len(results),
            "db_hash": db_hash,
            "files": [
                {
                    "success": r["success"],
                    "filename": r["filename"],
                    "file_id": r["file_id"],
                    "chunks_created": r["chunks"],
                    "db_hash": db_hash,
                }
                for r in results
            ],
        }

    def list_documents(self, db_hash: str) -> List[Dict]:
        collection_name = self._resolve_collection_name(db_hash)
        results, _ = self.qdrant.scroll(collection_name, limit=500, with_payload=True)
        files = {}
        for point in results:
            fid = point.payload.get("file_id", "unknown")
            fname = point.payload.get("filename", "unknown")
            if fid not in files:
                files[fid] = {"file_id": fid, "filename": fname, "chunks": 0}
            files[fid]["chunks"] += 1
        return list(files.values())

    def delete_document(self, db_hash: str, file_id: str) -> Dict:
        collection_name = self._resolve_collection_name(db_hash)
        self.qdrant.delete(
            collection_name,
            points_selector=Filter(
                must=[FieldCondition(key="file_id", match=MatchValue(value=file_id))]
            )
        )
        logger.info(f"Deleted file_id='{file_id}' from '{collection_name}'")
        return {"success": True, "file_id": file_id, "message": f"Deleted file_id='{file_id}'"}

    async def update_document(self, db_hash: str, file_id: str, new_file_content: bytes, new_filename: str) -> Dict[str, Any]:
        logger.info(f"Updating file_id='{file_id}' in '{db_hash}'")
        collection_name = self._resolve_collection_name(db_hash)
        self.qdrant.delete(
            collection_name,
            points_selector=Filter(
                must=[FieldCondition(key="file_id", match=MatchValue(value=file_id))]
            )
        )
        result = await self._process_file(new_file_content, new_filename, db_hash, file_id, collection_name)
        return {
            "success": True,
            "file_id": file_id,
            "filename": new_filename,
            "chunks_created": result["chunks"],
        }
