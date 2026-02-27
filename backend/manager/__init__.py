from model.ollama_client import get_ollama_client
from model.qdrant_client import get_qdrant_client
from .session_manager import SessionManager

qdrant = get_qdrant_client()
ollama = get_ollama_client()
session_manager = SessionManager()
