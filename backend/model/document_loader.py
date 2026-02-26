import re
import zipfile
from pathlib import Path
from typing import List
import aiofiles
import io
import tempfile
from PyPDF2 import PdfReader
import docx
from utils.logger.app_logger import get_logger

logger = get_logger()

CHUNK_SIZE = 500      # chars per chunk
CHUNK_OVERLAP = 100   # chars di overlap tra chunk consecutivi
SUPPORTED_EXTENSIONS = {'.pdf', '.txt', '.md', '.docx'}

class DocumentChunk:
    """Un chunk di documento con metadata."""
    def __init__(self, text: str, metadata: dict):
        self.text = text.strip()
        self.metadata = metadata

class DocumentLoader:
    """Parsing + chunking avanzato dei documenti."""

    def _split_into_chunks(self, text: str, metadata: dict) -> List[DocumentChunk]:
        text = re.sub(r'\n{3,}', '\n\n', text).strip()
        if not text:
            return []

        # Se il testo è sotto CHUNK_SIZE → chunk unico, niente split
        if len(text) <= CHUNK_SIZE:
            return [DocumentChunk(text, metadata.copy())]

        sentences = re.split(r'(?<=[.!?])\s+', text)
        sentences = [s.strip() for s in sentences if s.strip()]

        chunks = []
        current = ""

        for sentence in sentences:
            if len(current) + len(sentence) + 1 > CHUNK_SIZE and current:
                chunks.append(DocumentChunk(current.strip(), metadata.copy()))
                # Overlap: riparti con ultimi CHUNK_OVERLAP chars
                overlap = current[-CHUNK_OVERLAP:].strip()
                current = overlap + " " + sentence if overlap else sentence
            else:
                current = (current + " " + sentence).strip() if current else sentence

        # Residuo finale
        if current.strip():
            # Evita duplicato se uguale all'ultimo chunk
            if not chunks or chunks[-1].text != current.strip():
                chunks.append(DocumentChunk(current.strip(), metadata.copy()))

        return chunks

    async def load_documents(self, file_content: bytes, filename: str) -> List[DocumentChunk]:
        """Entry point: dispatch per tipo file."""
        ext = Path(filename).suffix.lower()

        if filename.lower().endswith('.zip'):
            return await self._load_zip(file_content)
        elif ext == '.pdf':
            return self._load_pdf(file_content, filename)
        elif ext in {'.txt', '.md'}:
            return self._load_text(file_content, filename)
        elif ext == '.docx':
            return self._load_docx(file_content, filename)
        else:
            raise ValueError(f"Formato non supportato: {ext}")

    async def _load_zip(self, zip_content: bytes) -> List[DocumentChunk]:
        """ZIP → carica ogni file supportato."""
        chunks = []
        with zipfile.ZipFile(io.BytesIO(zip_content), 'r') as zf:
            for name in zf.namelist():
                if Path(name).suffix.lower() in SUPPORTED_EXTENSIONS:
                    data = zf.read(name)
                    new_chunks = await self.load_documents(data, name)
                    chunks.extend(new_chunks)
                    logger.debug(f"ZIP: '{name}' → {len(new_chunks)} chunks")
        return chunks

    def _load_pdf(self, content: bytes, filename: str) -> List[DocumentChunk]:
        """PDF → chunk per pagina con overlap."""
        reader = PdfReader(io.BytesIO(content))
        chunks = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                page_chunks = self._split_into_chunks(
                    text,
                    {"source": "pdf", "page": i + 1, "filename": filename}
                )
                chunks.extend(page_chunks)
                logger.debug(f"PDF page {i+1} → {len(page_chunks)} chunks")
        return chunks

    def _load_text(self, content: bytes, filename: str) -> List[DocumentChunk]:
        """TXT/MD → chunk con overlap."""
        text = content.decode("utf-8", errors="ignore")
        chunks = self._split_into_chunks(
            text,
            {"source": "text", "filename": filename}
        )
        logger.debug(f"TEXT '{filename}' → {len(chunks)} chunks")
        return chunks

    def _load_docx(self, content: bytes, filename: str) -> List[DocumentChunk]:
        """DOCX → raggruppa paragrafi + chunk con overlap."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            tmp.write(content)
            tmp.flush()
            doc = docx.Document(tmp.name)

        # Unisci tutti i paragrafi in un unico testo
        full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        chunks = self._split_into_chunks(
            full_text,
            {"source": "docx", "filename": filename}
        )
        logger.debug(f"DOCX '{filename}' → {len(chunks)} chunks")
        return chunks
