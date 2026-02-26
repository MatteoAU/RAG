from typing import Optional
from pydantic import BaseModel
from datetime import datetime, timedelta
import jwt
from fastapi import Depends, HTTPException, Request, FastAPI, Form
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from utils.config.settings import get_settings
from utils.logger.app_logger import get_logger
from model.qdrant_client import get_qdrant_client
from model.ollama_client import get_ollama_client
from utils.logger.security_logger import log_security_event, SecurityEventType
from manager.collection_manager import CollectionManager
from fastapi import UploadFile, File
from manager.document_manager import DocumentManager
from manager.query_manager import QueryManager

settings = get_settings()
logger = get_logger()
security = HTTPBearer()
manager = CollectionManager()
document_manager = DocumentManager()
query_manager = QueryManager()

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

@app.post("/create-vectorDB/")
async def create_vector_db(
    request: Request,
    collection_name: Optional[str] = Form(None),  # ← OPZIONALE
    token: dict = Depends(verify_token),
):
    """Crea vectorDB con nome (duplicati → errore)."""
    if not collection_name or collection_name.strip() == "":
        raise HTTPException(status_code=400, detail="collection_name required")

    collection_name = collection_name.strip()
    
    try:
        # Check se esiste già
        existing = manager.list_collections()
        for coll in existing:
            if coll["display_name"] == collection_name.lower():
                raise HTTPException(
                    status_code=409,  # Conflict
                    detail=f"Collection '{collection_name}' already exists (db_hash: {coll['db_hash']})"
                )
        
        # Crea
        result = manager.create_collection(collection_name)
        log_security_event(
            request, 
            SecurityEventType.DATABASE_OPERATION, 
            token.get("sub"), 
            details=f"Created {result['db_hash']}_{collection_name}",
        )
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create vectorDB failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/list-vectorDBs/")
async def list_collections(request: Request, token: dict = Depends(verify_token)):
    """Lista tutte le collections."""
    try:
        collections = manager.list_collections()
        return {"collections": collections, "total": len(collections)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/delete-vectorDB/{db_hash}")
async def delete_collection(db_hash: str, request: Request, token: dict = Depends(verify_token)):
    result = manager.delete_collection(db_hash)
    log_security_event(request, SecurityEventType.DATABASE_OPERATION, token.get("sub"), details=result["message"])
    return result

@app.post("/upload-document/")
async def upload_document(
    db_hash: str = Form(...),
    file: UploadFile = File(...),
    token: dict = Depends(verify_token),
):
    content = await file.read()
    return await document_manager.upload_file(content, file.filename, db_hash)


@app.post("/upload-zip/")
async def upload_zip(
    db_hash: str = Form(...),
    file: UploadFile = File(...),
    token: dict = Depends(verify_token),
):
    if not file.filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="File deve essere .zip")
    content = await file.read()
    return await document_manager.upload_zip(content, db_hash)


@app.get("/list-documents/{db_hash}")
async def list_documents(db_hash: str, token: dict = Depends(verify_token)):
    result = document_manager.list_documents(db_hash)
    return {"documents": result, "total": len(result)}


@app.delete("/delete-document/")
async def delete_document(
    db_hash: str = Form(...),
    file_id: str = Form(...),
    token: dict = Depends(verify_token),
):
    return document_manager.delete_document(db_hash, file_id)


@app.put("/update-document/")
async def update_document(
    db_hash: str = Form(...),
    file_id: str = Form(...),
    file: UploadFile = File(...),
    token: dict = Depends(verify_token),
):
    content = await file.read()
    return await document_manager.update_document(db_hash, file_id, content, file.filename)

@app.post("/query/")
async def query_collection(
    db_hash: str = Form(...),
    question: str = Form(...),
    token: dict = Depends(verify_token),
):
    """RAG query su una collection."""
    if not question.strip():
        raise HTTPException(status_code=400, detail="question required")

    try:
        result = await query_manager.query(db_hash, question.strip())
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))