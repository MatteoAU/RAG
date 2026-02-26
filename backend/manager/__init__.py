from model.ollama_client import get_ollama_client
from model.qdrant_client import get_qdrant_client

qdrant = get_qdrant_client()
ollama = get_ollama_client()
