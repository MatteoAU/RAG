import zipfile
from pathlib import Path
from typing import List, AsyncIterator
import aiofiles
from PyPDF2 import PdfReader
import docx
import magic
from bs4 import BeautifulSoup
from utils.logger.app_logger import get_logger

logger = get_logger()
SUPPORTED_EXTENSIONS = {'.pdf', '.txt', '.md', '.docx', '.html', '.csv', '.json'}

class DocumentChunk:
    """Un chunk di documento con metadata."""
    def __init__(self, text: str, metadata: dict):
        self.text = text.strip()
        self.metadata = metadata


class DocumentLoader:
    """Carica/parsifica documenti multipli."""
    
    async def load_documents(self, file_path: str | bytes, original_filename: str) -> List[DocumentChunk]:
        """Carica singolo file → lista chunks."""
        path = Path(file_path) if isinstance(file_path, str) else None
        
        # ZIP → esplodi in memoria
        if original_filename.lower().endswith('.zip'):
            return await self._load_zip(file_path)
        
        # File singolo
        mime = magic.from_buffer(file_path[:2048] if isinstance(file_path, bytes) else open(file_path, 'rb').read(2048), mime=True)
        ext = Path(original_filename).suffix.lower()
        
        if ext == '.pdf':
            return await self._load_pdf(file_path)
        elif ext in {'.txt', '.md'}:
            return await self._load_text(file_path)
        elif ext == '.docx':
            return await self._load_docx(file_path)
        elif ext == '.html':
            return await self._load_html(file_path)
        else:
            logger.warning(f"Unsupported: {ext} (mime: {mime})")
            raise ValueError(f"Formato non supportato: {ext}")
    
    async def _load_zip(self, zip_path: str | bytes) -> List[DocumentChunk]:
        """Estrae ZIP → tutti documenti."""
        chunks = []
        with zipfile.ZipFile(zip_path, 'r') as zf:
            for name in zf.namelist():
                if Path(name).suffix.lower() in SUPPORTED_EXTENSIONS:
                    data = zf.read(name)
                    new_chunks = await self.load_documents(data, name)
                    chunks.extend(new_chunks)
        return chunks
    
    async def _load_pdf(self, path: str | bytes) -> List[DocumentChunk]:
        """PDF → text per pagina."""
        chunks = []
        reader = PdfReader(path)
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            chunks.append(DocumentChunk(text, {"page": i+1, "source": "pdf"}))
        return chunks
    
    async def _load_text(self, path: str | bytes) -> List[DocumentChunk]:
        """TXT/MD → singolo chunk."""
        if isinstance(path, str):
            async with aiofiles.open(path, 'r', encoding='utf-8') as f:
                text = await f.read()
        else:
            text = path.decode('utf-8')
        return [DocumentChunk(text, {"source": "text"})]
    
    async def _load_docx(self, path: str | bytes) -> List[DocumentChunk]:
        """DOCX → paragrafi."""
        doc = docx.Document(path)
        chunks = []
        for i, para in enumerate(doc.paragraphs):
            if para.text.strip():
                chunks.append(DocumentChunk(para.text, {"paragraph": i+1}))
        return chunks
    
    async def _load_html(self, path: str | bytes) -> List[DocumentChunk]:
        """HTML → testo pulito (usa BeautifulSoup)."""
        if isinstance(path, str):
            async with aiofiles.open(path, 'r') as f:
                html = await f.read()
        else:
            html = path.decode()
        soup = BeautifulSoup(html, 'html.parser')
        text = soup.get_text()
        return [DocumentChunk(text, {"source": "html"})]
