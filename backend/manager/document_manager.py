from typing import List, Dict, Any
from pathlib import Path
import zipfile
import tempfile
import io
import uuid
from PyPDF2 import PdfReader
import docx
from qdrant_client.http.models import Filter, FieldCondition, MatchValue, PointStruct
from model.qdrant_client import get_qdrant_client
from model.ollama_client import get_ollama_client
from utils.logger.app_logger import get_logger

logger = get_logger()
CHUNK_SIZE = 800

class DocumentManager:

    def __init__(self):
        self.qdrant = get_qdrant_client()
        self.ollama = get_ollama_client()

    def _resolve_collection_name(self, db_hash: str) -> str:
        """Trova il full_name della collection dal db_hash."""
        cols = self.qdrant.get_collections()
        for col in cols.collections:
            if col.name.startswith(db_hash):
                return col.name
        raise ValueError(f"Nessuna collection trovata con db_hash: {db_hash}")

    async def _process_file(self, file_content: bytes, filename: str, db_hash: str, file_id: str, collection_name: str) -> Dict[str, Any]:
        """Parsifica + embed + upsert singolo file."""
        chunks = await self._parse_file(file_content, filename)
        if not chunks:
            return {"filename": filename, "file_id": file_id, "chunks": 0, "success": False}

        texts = [c["text"] for c in chunks]
        embeddings = self.ollama.embed(texts)

        points = []
        for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
            points.append(PointStruct(
                id=str(uuid.uuid4()),   # ID univoco per ogni chunk
                vector=emb,
                payload={
                    **chunk,
                    "db_hash": db_hash,
                    "filename": filename,
                    "file_id": file_id,  # ID univoco del FILE (stesso per tutti i chunks)
                    "chunk_index": i,
                }
            ))

        self.qdrant.upsert(collection_name, points)
        return {"filename": filename, "file_id": file_id, "chunks": len(points), "success": True}

    async def upload_file(self, file_content: bytes, filename: str, db_hash: str) -> Dict[str, Any]:
        """Upload singolo file → Qdrant."""
        logger.info(f"Uploading '{filename}' → '{db_hash}'")
        collection_name = self._resolve_collection_name(db_hash)
        file_id = str(uuid.uuid4())  # ID univoco per questo file

        result = await self._process_file(file_content, filename, db_hash, file_id, collection_name)
        logger.info(f"Stored {result['chunks']} vectors in '{collection_name}'")
        return {
            "success": True,
            "filename": filename,
            "file_id": file_id,
            "chunks": result["chunks"],
            "collection": collection_name,
            "db_hash": db_hash,
        }

    async def upload_zip(self, zip_content: bytes, db_hash: str) -> Dict[str, Any]:
        """Upload ZIP → estrai + carica ogni file con file_id univoco."""
        logger.info(f"Uploading ZIP → '{db_hash}'")
        collection_name = self._resolve_collection_name(db_hash)

        results = []
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp:
            tmp.write(zip_content)
            tmp.flush()
            with zipfile.ZipFile(tmp.name, "r") as zf:
                for name in zf.namelist():
                    ext = Path(name).suffix.lower()
                    if ext in {".txt", ".md", ".pdf", ".docx"}:
                        data = zf.read(name)
                        file_id = str(uuid.uuid4())
                        res = await self._process_file(data, name, db_hash, file_id, collection_name)
                        results.append(res)
                        logger.info(f"Loaded '{name}' → file_id: {file_id}")

        return {
            "success": True,
            "files_processed": len(results),
            "collection": collection_name,
            "db_hash": db_hash,
            "files": results,
        }

    def list_documents(self, db_hash: str) -> List[Dict]:
        """Lista file con file_id nella collection."""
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
        """Elimina file tramite file_id."""
        collection_name = self._resolve_collection_name(db_hash)
        self.qdrant.delete(
            collection_name,
            points_selector=Filter(
                must=[FieldCondition(key="file_id", match=MatchValue(value=file_id))]
            )
        )
        logger.info(f"Deleted file_id='{file_id}' from '{collection_name}'")
        return {"success": True, "deleted_file_id": file_id}

    async def update_document(self, db_hash: str, file_id: str, new_file_content: bytes, new_filename: str) -> Dict[str, Any]:
        """Sostituisce file: elimina vecchio + carica nuovo con stesso file_id."""
        logger.info(f"Updating file_id='{file_id}' in '{db_hash}'")
        collection_name = self._resolve_collection_name(db_hash)

        # 1. Elimina chunks vecchi
        self.qdrant.delete(
            collection_name,
            points_selector=Filter(
                must=[FieldCondition(key="file_id", match=MatchValue(value=file_id))]
            )
        )

        # 2. Carica nuovo con STESSO file_id
        result = await self._process_file(new_file_content, new_filename, db_hash, file_id, collection_name)
        logger.info(f"Updated file_id='{file_id}' → {result['chunks']} chunks")
        return {
            "success": True,
            "file_id": file_id,
            "filename": new_filename,
            "chunks": result["chunks"],
            "collection": collection_name,
        }

    async def _parse_file(self, content: bytes, filename: str) -> List[Dict]:
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            return self._parse_pdf(content)
        elif ext in {".txt", ".md"}:
            return self._parse_text(content, filename)
        elif ext == ".docx":
            return self._parse_docx(content)
        else:
            raise ValueError(f"Formato non supportato: {ext}")

    def _parse_pdf(self, content: bytes) -> List[Dict]:
        reader = PdfReader(io.BytesIO(content))
        chunks = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                for j in range(0, len(text), CHUNK_SIZE):
                    chunks.append({"text": text[j:j+CHUNK_SIZE], "source": "pdf", "page": i+1})
        return chunks

    def _parse_text(self, content: bytes, filename: str) -> List[Dict]:
        text = content.decode("utf-8", errors="ignore")
        return [
            {"text": text[i:i+CHUNK_SIZE], "source": "text", "filename": filename}
            for i in range(0, len(text), CHUNK_SIZE)
        ]

    def _parse_docx(self, content: bytes) -> List[Dict]:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            tmp.write(content)
            tmp.flush()
            doc = docx.Document(tmp.name)
            return [
                {"text": p.text[:CHUNK_SIZE], "source": "docx"}
                for p in doc.paragraphs if p.text.strip()
            ]
