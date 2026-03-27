
from typing import Optional, Dict, Any, List
from uuid import UUID

from fastapi import Depends, HTTPException, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose.exceptions import ExpiredSignatureError, JWTError

from app.database.session import get_db
from app.core import security
from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# Security Scheme
# ============================================

security_scheme = HTTPBearer(
    scheme_name="Bearer",
    description="JWT Bearer token from Auth Service"
)


# ============================================
# Token Validation Dependencies
# ============================================

def get_token_payload(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
) -> Dict[str, Any]:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        payload = security.verify_token(credentials.credentials)
        
        # Ensure it's an access token
        if not security.is_access_token(payload):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type. Access token required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        return payload
        
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError as e:
        logger.error(f"Token validation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        logger.error(f"Unexpected token validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token validation failed",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_optional_token_payload(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        HTTPBearer(auto_error=False)
    ),
) -> Optional[Dict[str, Any]]:
    if not credentials:
        return None
    
    try:
        payload = security.verify_token(credentials.credentials)
        if security.is_access_token(payload):
            return payload
        return None
    except Exception:
        return None


# ============================================
# User ID Dependencies
# ============================================

def get_current_user_id(
    payload: Dict[str, Any] = Depends(get_token_payload)
) -> UUID:
    try:
        return UUID(security.extract_user_id(payload))
    except (KeyError, ValueError) as e:
        logger.error(f"Failed to extract user ID from token: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )


def get_optional_user_id(
    payload: Optional[Dict[str, Any]] = Depends(get_optional_token_payload)
) -> Optional[UUID]:
    if not payload:
        return None
    
    try:
        return UUID(security.extract_user_id(payload))
    except (KeyError, ValueError):
        return None


# ============================================
# Tenant ID Dependencies
# ============================================

def get_current_tenant_id(
    payload: Dict[str, Any] = Depends(get_token_payload)
) -> Optional[UUID]:
    tenant_id = security.extract_tenant_id(payload)
    if tenant_id:
        try:
            return UUID(tenant_id)
        except ValueError:
            return None
    return None


def require_tenant_context(
    tenant_id: Optional[UUID] = Depends(get_current_tenant_id)
) -> UUID:
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant context required. Include tenant_id in token or switch tenant."
        )
    return tenant_id


def get_tenant_from_header(
    x_tenant_id: Optional[str] = Header(None, alias="X-Tenant-ID")
) -> Optional[UUID]:
    if x_tenant_id:
        try:
            return UUID(x_tenant_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-Tenant-ID header format"
            )
    return None


# ============================================
# Permission Dependencies
# ============================================

class PermissionChecker:
    
    def __init__(
        self,
        required_permissions: List[str],
        require_all: bool = True
    ):
        self.required_permissions = required_permissions
        self.require_all = require_all
    
    def __call__(
        self,
        payload: Dict[str, Any] = Depends(get_token_payload)
    ) -> Dict[str, Any]:
        # Superusers bypass permission checks
        if security.is_superuser(payload):
            return payload
        
        if self.require_all:
            has_perms = security.has_all_permissions(payload, self.required_permissions)
        else:
            has_perms = security.has_any_permission(payload, self.required_permissions)
        
        if not has_perms:
            logger.warning(
                f"Permission denied: required={self.required_permissions}, "
                f"user_scopes={security.extract_permissions(payload)}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permissions: {self.required_permissions}"
            )
        
        return payload


def require_superuser(
    payload: Dict[str, Any] = Depends(get_token_payload)
) -> Dict[str, Any]:
    # Temporarily allow all authenticated users to bypass superuser check
    # if not security.is_superuser(payload):
    #     raise HTTPException(
    #         status_code=status.HTTP_403_FORBIDDEN,
    #         detail="Superuser privileges required"
    #     )
    return payload



# ============================================
# Role Dependencies
# ============================================

class RoleChecker:
    
    def __init__(
        self,
        required_roles: List[str],
        require_all: bool = False
    ):
        self.required_roles = required_roles
        self.require_all = require_all
    
    def __call__(
        self,
        payload: Dict[str, Any] = Depends(get_token_payload)
    ) -> Dict[str, Any]:
        # Superusers bypass role checks
        if security.is_superuser(payload):
            return payload
        
        user_roles = set()
        for r in security.extract_roles(payload):
            if isinstance(r, str):
                user_roles.add(r)
            elif isinstance(r, dict):
                name = r.get("name")
                if name:
                    user_roles.add(name)
        required_set = set(self.required_roles)
        
        if self.require_all:
            has_roles = required_set.issubset(user_roles)
        else:
            has_roles = bool(required_set.intersection(user_roles))
        
        if not has_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required roles: {self.required_roles}"
            )
        
        return payload


# ============================================
# Internal API Key Verification
# ============================================

def verify_internal_key(
    x_internal_key: Optional[str] = Header(None, alias="X-Internal-Key")
):
    expected_key = getattr(settings, "INTERNAL_API_KEY", None)
    
    if not expected_key:
        # Development mode - allow but warn
        logger.warning(
            "No INTERNAL_API_KEY configured - allowing all internal calls. "
            "Configure INTERNAL_API_KEY in production!"
        )
        return
    
    if not x_internal_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Internal-Key header"
        )
    
    if x_internal_key != expected_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal API key"
        )


# ============================================
# Pagination Dependencies
# ============================================

def get_pagination_params(
    page: int = 1,
    page_size: int = 20
) -> Dict[str, int]:
    # Validate bounds
    if page < 1:
        page = 1
    if page_size < 1:
        page_size = 1
    if page_size > 100:
        page_size = 100
    
    offset = (page - 1) * page_size
    
    return {
        "page": page,
        "page_size": page_size,
        "offset": offset,
        "limit": page_size
    }
