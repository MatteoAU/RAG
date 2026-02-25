from enum import Enum
from typing import Optional, Any
from fastapi import Request
from backend.utils.logger.app_logger import logger

class SecurityEventType(str, Enum):
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILURE = "login_failure"
    TOKEN_CREATION = "token_creation"
    TOKEN_VALIDATION = "token_validation"
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    DATABASE_OPERATION = "database_operation"
    API_REQUEST = "api_request"

def log_security_event(
    request: Request,
    event_type: SecurityEventType,
    user: str = "unknown",
    status: str = "info",
    details: str = "",
    extra: Optional[dict[str, Any]] = None,
):
    msg = f"[SEC] {event_type.value.upper()} | User: {user} | {details}"
    
    log_data = {
        "event_type": event_type.value,
        "user": user,
        "client_ip": request.client.host,
        "details": details,
    }
    if extra:
        log_data.update(extra)
    
    getattr(logger, status)(msg, extra=log_data)
