from pydantic import BaseModel
from datetime import datetime, timedelta
import jwt
from fastapi import Depends, HTTPException, Request, FastAPI, Form
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
from backend.utils.config.settings import get_settings
from backend.utils.logger.app_logger import get_logger
from backend.model.qdrant_client import get_qdrant_client
from backend.model.ollama_client import get_ollama_client
from backend.utils.logger.security_logger import log_security_event, SecurityEventType

settings = get_settings()
logger = get_logger()
security = HTTPBearer()

class TokenRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/docs" if settings.debug else None,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health/")
async def health_check(request: Request):
    """Health check pubblico."""
    logger.info("Health check richiesto")
    return {
        "status": "healthy",
        "qdrant": True,
        "ollama": True,
        "debug": settings.debug,
    }

@app.post("/token/", response_model=TokenResponse)
async def generate_token(request: Request, token_request: TokenRequest):
    """Login → JWT token."""
    if (token_request.username != settings.user or 
        token_request.password != settings.password.get_secret_value()):
        log_security_event(
            request=request,
            event_type=SecurityEventType.LOGIN_FAILURE,
            user=token_request.username,
        )
        raise HTTPException(status_code=401, detail="Credenziali non valide")

    expiration = datetime.utcnow() + timedelta(hours=settings.jwt_expiration)
    payload = {"sub": token_request.username, "exp": expiration}
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm)

    log_security_event(
        request=request,
        event_type=SecurityEventType.LOGIN_SUCCESS,
        user=token_request.username,
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.jwt_expiration * 3600,
    )

async def verify_token(request: Request, credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verifica JWT Bearer token."""
    try:
        payload = jwt.decode(
            credentials.credentials, 
            settings.jwt_secret.get_secret_value(), 
            algorithms=[settings.jwt_algorithm]
        )
        log_security_event(
            request=request,
            event_type=SecurityEventType.TOKEN_VALIDATION,
            user=payload.get("sub", "unknown"),
        )
        return payload
    except jwt.ExpiredSignatureError:
        log_security_event(request=request, event_type=SecurityEventType.UNAUTHORIZED_ACCESS, details="Token scaduto")
        raise HTTPException(status_code=401, detail="Token scaduto")
    except jwt.InvalidTokenError:
        log_security_event(request=request, event_type=SecurityEventType.UNAUTHORIZED_ACCESS, details="Token non valido")
        raise HTTPException(status_code=401, detail="Token non valido")

import secrets  

@app.post("/create-collection/")
async def create_collection(
    request: Request,
    collection_name: str = Form(...),
    token: dict = Depends(verify_token),
):
    """Crea collection con db_hash univoco + dimensione automatica."""
    logger.info(f"Create collection '{collection_name}' by {token.get('sub')}")

    qdrant = get_qdrant_client()
    ollama_client = get_ollama_client()

    # 1. Genera db_hash univoco
    db_hash = secrets.token_hex(8)  # 16 caratteri
    full_collection_name = f"{db_hash}_{collection_name.lower().replace(' ', '_')}"

    log_security_event(
        request=request,
        event_type=SecurityEventType.DATABASE_OPERATION,
        user=token.get("sub"),
        details=f"Creating collection '{full_collection_name}' (hash: {db_hash})",
    )

    # 2. Rileva dimensione embedding
    try:
        test_embedding = ollama_client.embed(["test"])
        embedding_dim = len(test_embedding[0])
        logger.info(f"Embedding dim detected: {embedding_dim}")
    except Exception as e:
        log_security_event(request=request, event_type=SecurityEventType.DATABASE_OPERATION, status="error", details=str(e))
        raise HTTPException(status_code=500, detail=f"Cannot detect embedding dim: {e}")

    # 3. Crea collection
    try:
        qdrant.create_collection(
            collection_name=full_collection_name,
            vectors_config={"size": embedding_dim, "distance": "Cosine"},
        )
        logger.info(f"Collection '{full_collection_name}' created successfully")
        
        return {
            "message": f"Collection created successfully",
            "db_hash": db_hash,  # ← ID univoco per il client
            "collection_name": collection_name,
            "full_collection_name": full_collection_name,
            "vector_size": embedding_dim,
            "embedding_model": settings.ollama_embedding_model,
        }
    except Exception as e:
        logger.error(f"Failed to create collection: {e}")
        raise HTTPException(status_code=400, detail=str(e))
