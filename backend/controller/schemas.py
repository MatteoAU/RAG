from typing import Optional, List
from pydantic import BaseModel

# ─── AUTH ────────────────────────────────────────────────

class TokenRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int

# ─── COLLECTION ──────────────────────────────────────────

class CollectionCreateResponse(BaseModel):
    success: bool
    db_hash: str
    collection_name: str
    full_name: str
    vector_size: int

class CollectionInfo(BaseModel):
    db_hash: str
    full_name: str
    display_name: str
    # vectors_count: int
    points_count: int

class CollectionListResponse(BaseModel):
    collections: List[CollectionInfo]
    total: int

class CollectionDeleteResponse(BaseModel):
    success: bool
    db_hash: str
    message: str

# ─── DOCUMENT ────────────────────────────────────────────

class DocumentInfo(BaseModel):
    file_id: str
    filename: str
    chunks: int
    uploaded_at: Optional[str] = None

class DocumentUploadResponse(BaseModel):
    success: bool
    file_id: str
    filename: str
    chunks_created: int
    db_hash: str

class DocumentListResponse(BaseModel):
    documents: List[DocumentInfo]
    total: int

class DocumentDeleteResponse(BaseModel):
    success: bool
    file_id: str
    message: str

class ZipUploadResponse(BaseModel):
    success: bool
    files_processed: int
    db_hash: str
    files: List[DocumentUploadResponse]
    
# ─── QUERY ───────────────────────────────────────────────

class SourceInfo(BaseModel):
    filename: str
    file_id: str
    score: Optional[float] = None

class QueryResponse(BaseModel):
    answer: str
    source: Optional[SourceInfo] = None
    db_hash: str
    question: str
    session_id: Optional[str] = None 

# ─── SESSION ─────────────────────────────────────────────

class SessionCreateResponse(BaseModel):
    session_id: str
    db_hash: str

class SessionInfo(BaseModel):
    session_id: str
    db_hash: str
    messages: int
    created_at: Optional[str] = None

class SessionListResponse(BaseModel):
    sessions: List[SessionInfo]
    total: int

class ChatMessage(BaseModel):
    role: str
    content: str
    created_at: Optional[str] = None

class SessionDetailResponse(BaseModel):
    session_id: str
    db_hash: str
    messages: List[ChatMessage]
    total_messages: int
    created_at: Optional[str] = None

# ── Warmup ──────────────────────────────────────────

class ModelWarmupResult(BaseModel):
    model: str
    status: str  # "warm" | "failed"
    error: Optional[str] = None

class QdrantWarmupResult(BaseModel):
    status: str  # "reachable" | "failed"
    error: Optional[str] = None

class WarmupModelsResult(BaseModel):
    llm: ModelWarmupResult
    embedding: ModelWarmupResult
    qdrant: QdrantWarmupResult

class WarmupResponse(BaseModel):
    is_warm: bool
    models: WarmupModelsResult

class WarmupStatusResponse(BaseModel):
    is_warm: bool