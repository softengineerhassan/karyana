
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import httpx

from jose import jwt, jwk
from jose.exceptions import JWTError, ExpiredSignatureError

from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)


# ============================================
# JWKS Cache
# ============================================

_jwks_cache: Dict[str, Any] = {}
_jwks_cache_expiry: Optional[datetime] = None
_JWKS_CACHE_TTL_HOURS = 1


def get_jwks() -> Dict[str, Any]:
    global _jwks_cache, _jwks_cache_expiry
    
    now = datetime.utcnow()
    
    # Return cached if valid
    if _jwks_cache and _jwks_cache_expiry and now < _jwks_cache_expiry:
        return _jwks_cache
    
    # Fetch fresh JWKS
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(settings.AUTH_SERVICE_JWKS_URL)
            response.raise_for_status()
            _jwks_cache = response.json()
            _jwks_cache_expiry = now + timedelta(hours=_JWKS_CACHE_TTL_HOURS)
            logger.info("JWKS cache refreshed from Auth Service")
            return _jwks_cache
    except httpx.RequestError as e:
        logger.error(f"Failed to fetch JWKS (network error): {e}")
        if _jwks_cache:
            logger.warning("Using stale JWKS cache due to network error")
            return _jwks_cache
        raise
    except httpx.HTTPStatusError as e:
        logger.error(f"Failed to fetch JWKS (HTTP error): {e.response.status_code}")
        if _jwks_cache:
            logger.warning("Using stale JWKS cache due to HTTP error")
            return _jwks_cache
        raise
    except Exception as e:
        logger.error(f"Failed to fetch JWKS (unexpected error): {e}")
        if _jwks_cache:
            logger.warning("Using stale JWKS cache")
            return _jwks_cache
        raise


def clear_jwks_cache():
    global _jwks_cache, _jwks_cache_expiry
    _jwks_cache = {}
    _jwks_cache_expiry = None
    logger.info("JWKS cache cleared")


def get_public_key(kid: str):
    jwks_data = get_jwks()
    
    for key_data in jwks_data.get("keys", []):
        if key_data.get("kid") == kid:
            return jwk.construct(key_data)
    
    # Key not found - try refreshing cache
    clear_jwks_cache()
    jwks_data = get_jwks()
    
    for key_data in jwks_data.get("keys", []):
        if key_data.get("kid") == kid:
            return jwk.construct(key_data)
    
    raise ValueError(f"Key with kid={kid} not found in JWKS")


# ============================================
# Token Verification
# ============================================

def verify_token(token: str) -> Dict[str, Any]:
    try:
        # Decode header to get kid
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")
        
        if not kid:
            raise JWTError("Token missing kid in header")
        
        # Get public key
        public_key = get_public_key(kid)
        
        # Verify and decode
        payload = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            options={
                "verify_aud": False,  # We don't enforce audience
                "verify_iss": True,
                "verify_exp": True,
                "verify_iat": True,
            },
            issuer="auth.zoovana"
        )
        
        return payload
        
    except ExpiredSignatureError:
        logger.debug("Token has expired")
        raise
    except JWTError as e:
        logger.error(f"JWT verification failed: {e}")
        raise


def decode_token_unsafe(token: str) -> Dict[str, Any]:
    try:
        return jwt.get_unverified_claims(token)
    except JWTError as e:
        logger.error(f"Failed to decode token: {e}")
        raise


# ============================================
# Claim Extraction Helpers
# ============================================

def extract_user_id(payload: Dict[str, Any]) -> str:
    return payload["sub"]


def extract_tenant_id(payload: Dict[str, Any]) -> Optional[str]:
    return payload.get("tenant_id")


def extract_roles(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    return payload.get("roles", [])


def extract_permissions(payload: Dict[str, Any]) -> List[str]:
    return payload.get("scp", [])


def has_permission(payload: Dict[str, Any], permission: str) -> bool:
    scopes = extract_permissions(payload)
    return permission in scopes


def has_any_permission(payload: Dict[str, Any], permissions: List[str]) -> bool:
    scopes = set(extract_permissions(payload))
    return bool(scopes.intersection(permissions))


def has_all_permissions(payload: Dict[str, Any], permissions: List[str]) -> bool:
    scopes = set(extract_permissions(payload))
    return set(permissions).issubset(scopes)


def is_superuser(payload: Dict[str, Any]) -> bool:
    # Temporarily allow all users to be treated as superusers
    return True

    # roles = extract_roles(payload)
    # for r in roles:
    #     if isinstance(r, str):
    #         # New string format - just role name
    #         if r == "super_admin":
    #             return True
    #     elif isinstance(r, dict):
    #         # Legacy dict format
    #         if r.get("name") == "super_admin" and r.get("scope") == "global":
    #             return True
    # return False


def get_token_type(payload: Dict[str, Any]) -> str:
    return payload.get("token_type", "unknown")


def is_access_token(payload: Dict[str, Any]) -> bool:
    return get_token_type(payload) == "access"


def is_refresh_token(payload: Dict[str, Any]) -> bool:
    return get_token_type(payload) == "refresh"
