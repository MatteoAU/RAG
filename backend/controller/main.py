from typing import Optional
from datetime import datetime, timedelta
from fastapi.responses import JSONResponse, StreamingResponse
import jwt
from fastapi import Depends, HTTPException, Request, FastAPI, Form, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from utils.config.settings import get_settings
from utils.logger.app_logger import get_logger
from utils.logger.security_logger import log_security_event, SecurityEventType
from manager.collection_manager import CollectionManager
from manager.document_manager import DocumentManager
from manager.query_manager import QueryManager
from manager.session_manager import SessionManager, MAX_HISTORY
from manager.warmup_manager import WarmupManager
from controller.schemas import (
    TokenRequest, TokenResponse,
    CollectionCreateResponse, CollectionListResponse, CollectionDeleteResponse,
    DocumentUploadResponse, DocumentListResponse, DocumentDeleteResponse, WarmupResponse, WarmupStatusResponse,ZipUploadResponse,
    QueryResponse,SessionCreateResponse, SessionListResponse, SessionDetailResponse
)

settings = get_settings()
logger = get_logger()
security = HTTPBearer()
manager = CollectionManager()
document_manager = DocumentManager()
query_manager = QueryManager()
session_manager = SessionManager()
warmup_manager = WarmupManager(
    ollama_client=manager.ollama,
    qdrant_client=manager.qdrant,
    settings=settings,
)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/docs" if settings.debug else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Session-Id"],
)

@app.get("/health/")
async def health_check(request: Request):
    return {"status": "healthy", "qdrant": True, "ollama": True, "debug": settings.debug}

@app.post("/token/", response_model=TokenResponse)
async def generate_token(request: Request, token_request: TokenRequest):
    if (token_request.username != settings.user or
        token_request.password != settings.password.get_secret_value()):
        log_security_event(request=request, event_type=SecurityEventType.LOGIN_FAILURE, user=token_request.username)
        raise HTTPException(status_code=401, detail="Credenziali non valide")

    expiration = datetime.utcnow() + timedelta(hours=settings.jwt_expiration)
    payload = {"sub": token_request.username, "exp": expiration}
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm)

    log_security_event(request=request, event_type=SecurityEventType.LOGIN_SUCCESS, user=token_request.username)
    return TokenResponse(access_token=token, token_type="bearer", expires_in=settings.jwt_expiration * 3600)

async def verify_token(request: Request, credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm]
        )
        log_security_event(request=request, event_type=SecurityEventType.TOKEN_VALIDATION, user=payload.get("sub", "unknown"))
        return payload
    except jwt.ExpiredSignatureError:
        log_security_event(request=request, event_type=SecurityEventType.UNAUTHORIZED_ACCESS, details="Token scaduto")
        raise HTTPException(status_code=401, detail="Token scaduto")
    except jwt.InvalidTokenError:
        log_security_event(request=request, event_type=SecurityEventType.UNAUTHORIZED_ACCESS, details="Token non valido")
        raise HTTPException(status_code=401, detail="Token non valido")

@app.post("/create-vectorDB/", response_model=CollectionCreateResponse)
async def create_vector_db(
    request: Request,
    collection_name: Optional[str] = Form(None),
    token: dict = Depends(verify_token),
):
    if not collection_name or collection_name.strip() == "":
        raise HTTPException(status_code=400, detail="collection_name required")

    collection_name = collection_name.strip()
    try:
        existing = manager.list_collections()
        for coll in existing:
            if coll["display_name"] == collection_name.lower():
                raise HTTPException(status_code=409, detail=f"Collection '{collection_name}' already exists (db_hash: {coll['db_hash']})")

        result = manager.create_collection(collection_name)
        log_security_event(request, SecurityEventType.DATABASE_OPERATION, token.get("sub"), details=f"Created {result['db_hash']}_{collection_name}")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create vectorDB failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/list-vectorDBs/", response_model=CollectionListResponse)
async def list_collections(request: Request, token: dict = Depends(verify_token)):
    try:
        collections = manager.list_collections()
        return {"collections": collections, "total": len(collections)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/delete-vectorDB/{db_hash}", response_model=CollectionDeleteResponse)
async def delete_collection(db_hash: str, request: Request, token: dict = Depends(verify_token)):
    result = manager.delete_collection(db_hash)
    log_security_event(request, SecurityEventType.DATABASE_OPERATION, token.get("sub"), details=result["message"])
    return result

@app.post("/upload-document/", response_model=DocumentUploadResponse)
async def upload_document(
    db_hash: str = Form(...),
    file: UploadFile = File(...),
    token: dict = Depends(verify_token),
):
    content = await file.read()
    return await document_manager.upload_file(content, file.filename, db_hash)

@app.post("/upload-zip/", response_model=ZipUploadResponse)
async def upload_zip(
    db_hash: str = Form(...),
    file: UploadFile = File(...),
    token: dict = Depends(verify_token),
):
    if not file.filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="File deve essere .zip")
    content = await file.read()
    return await document_manager.upload_zip(content, db_hash)

@app.get("/list-documents/{db_hash}", response_model=DocumentListResponse)
async def list_documents(db_hash: str, token: dict = Depends(verify_token)):
    result = document_manager.list_documents(db_hash)
    return {"documents": result, "total": len(result)}

@app.delete("/delete-document/", response_model=DocumentDeleteResponse)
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

@app.post("/query/", response_model=QueryResponse)
async def query_collection(
    db_hash: str = Form(...),
    question: str = Form(...),
    session_id: Optional[str] = Form(None),  # ← opzionale
    token: dict = Depends(verify_token),
):
    if not question.strip():
        raise HTTPException(status_code=400, detail="question required")

    # Recupera o crea sessione
    history = []
    if session_id:
        session = session_manager.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
        # Ultimi MAX_HISTORY scambi (role+content) per contesto LLM
        raw = session["history"][-(MAX_HISTORY * 2):]
        history = [{"role": m["role"], "content": m["content"]} for m in raw]
    else:
        # Crea sessione automaticamente
        session_id = session_manager.create_session(db_hash)

    try:
        result = await query_manager.query(
            db_hash=db_hash,
            question=question.strip(),
            session_id=session_id,
            history=history,
        )
        # Salva Q/A nella history
        session_manager.add_to_history(session_id, question.strip(), result["answer"])
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query/stream/")
async def query_collection_stream(
    db_hash: str = Form(...),
    question: str = Form(...),
    session_id: Optional[str] = Form(None),
    token: dict = Depends(verify_token),
):
    """Endpoint streaming per query RAG. Restituisce token per token."""
    if not question.strip():
        raise HTTPException(status_code=400, detail="question required")

    # Recupera o crea sessione
    history = []
    if session_id:
        session = session_manager.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
        # Ultimi MAX_HISTORY scambi (role+content) per contesto LLM
        raw = session["history"][-(MAX_HISTORY * 2):]
        history = [{"role": m["role"], "content": m["content"]} for m in raw]
    else:
        session_id = session_manager.create_session(db_hash)

    def generate():
        full_answer = ""
        for chunk in query_manager.query_stream(
            db_hash=db_hash,
            question=question.strip(),
            session_id=session_id,
            history=history,
        ):
            # Accumula per salvare nella history
            import json
            data = json.loads(chunk)
            if data.get("type") == "token":
                full_answer += data.get("content", "")
            yield f"data: {chunk}\n\n"

        # Salva nella history dopo lo streaming completo
        if full_answer:
            session_manager.add_to_history(session_id, question.strip(), full_answer)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Session-Id": session_id,
        }
    )

@app.post("/session/", response_model=SessionCreateResponse)
async def create_session(
    db_hash: str = Form(...),
    token: dict = Depends(verify_token),
):
    session_id = session_manager.create_session(db_hash)
    return {"session_id": session_id, "db_hash": db_hash}

@app.get("/sessions/", response_model=SessionListResponse)
async def list_sessions(
    db_hash: Optional[str] = None,  # ← parametro query opzionale
    token: dict = Depends(verify_token),
):
    sessions = session_manager.list_sessions(db_hash=db_hash)
    return {"sessions": sessions, "total": len(sessions)}

@app.get("/session/{session_id}", response_model=SessionDetailResponse)
async def get_session(session_id: str, token: dict = Depends(verify_token)):
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    return {
        "session_id": session_id,
        "db_hash": session["db_hash"],
        "messages": session["history"],
        "total_messages": len(session["history"]),
        "created_at": session.get("created_at"),
    }

@app.post("/session/reset/")
async def reset_session(
    session_id: str = Form(...),
    token: dict = Depends(verify_token),
):
    """Chiamato alla chiusura della chat → elimina sessione."""
    session_manager.delete_session(session_id)
    return {"success": True, "message": "Session reset"}

@app.delete("/session/{session_id}")
async def delete_session(session_id: str, token: dict = Depends(verify_token)):
    session_manager.delete_session(session_id)
    return {"success": True, "session_id": session_id}

@app.post("/warmup/", response_model=WarmupResponse)
async def warmup(token: dict = Depends(verify_token)):
    result = warmup_manager.warmup()
    status_code = 200 if result["is_warm"] else 207
    return JSONResponse(status_code=status_code, content=result)

@app.get("/warmup/status/", response_model=WarmupStatusResponse)
async def warmup_status(token: dict = Depends(verify_token)):
    return {"is_warm": warmup_manager.is_warm()}

# @app.get("/debug/collection/{db_hash}")
# async def debug_collection(db_hash: str, token: dict = Depends(verify_token)):
#     """Debug endpoint per ispezionare i contenuti di una collection."""
#     try:
#         # Trova collection
#         cols = manager.qdrant.get_collections()
#         collection_name = None
#         for col in cols.collections:
#             if col.name.startswith(db_hash):
#                 collection_name = col.name
#                 break

#         if not collection_name:
#             return {"error": f"Collection {db_hash} not found"}

#         # Scroll primi 10 punti
#         results, _ = manager.qdrant.scroll(
#             collection_name=collection_name,
#             limit=10,
#             with_payload=True,
#             with_vectors=False,
#         )

#         points_preview = []
#         for point in results:
#             payload = point.payload or {}
#             points_preview.append({
#                 "id": str(point.id),
#                 "filename": payload.get("filename", "MISSING"),
#                 "file_id": payload.get("file_id", "MISSING"),
#                 "chunk_index": payload.get("chunk_index", "MISSING"),
#                 "text_preview": (payload.get("text", "")[:200] + "...") if payload.get("text") else "EMPTY",
#                 "payload_keys": list(payload.keys()),
#             })

#         return {
#             "collection_name": collection_name,
#             "total_points_sampled": len(points_preview),
#             "points": points_preview,
#         }
#     except Exception as e:
#         logger.error(f"Debug failed: {e}")
#         return {"error": str(e)}

@app.on_event("startup")
async def startup_event():
    import asyncio
    async def _background_warmup():
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, warmup_manager.warmup)
        if result["is_warm"]:
            logger.info("✅ System fully warm and ready")
        else:
            logger.warning(f"⚠️ Partial warmup: {result['models']}")
    logger.info("🔥 System startup — warming up in background...")
    asyncio.create_task(_background_warmup())
