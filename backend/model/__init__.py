from .document_loader import DocumentLoader
from .ollama_client import OllamaClient, get_ollama_client
from .qdrant_client import get_qdrant_client

ollama_client = get_ollama_client()
qdrant_client = get_qdrant_client()
document_loader = DocumentLoader()

