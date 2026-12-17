import os
from functools import lru_cache
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jwt import PyJWKClient
from .observability import event

bearer = HTTPBearer(auto_error=False)
DOMAIN = os.getenv("AUTH0_DOMAIN", "").strip()
AUDIENCE = os.getenv("AUTH0_AUDIENCE", "").strip()
DEV_AUTH = os.getenv("DEV_AUTH", "false").lower() == "true"

@lru_cache
def jwks():
    if not DOMAIN: raise RuntimeError("AUTH0_DOMAIN no configurado")
    return PyJWKClient(f"https://{DOMAIN}/.well-known/jwks.json")

def principal(request: Request, credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    if DEV_AUTH and not DOMAIN:
        role = request.headers.get("x-role", "admin")
        return {"sub": "demo-user", "permissions": ["catalog:read"] if role == "reader" else ["catalog:read", "catalog:write"]}
    if not credentials:
        event("WARNING", operation="auth.rejected", request_id=getattr(request.state, "request_id", None), reason="missing_token")
        raise HTTPException(401, "Se requiere autenticación", headers={"WWW-Authenticate": "Bearer"})
    try:
        key = jwks().get_signing_key_from_jwt(credentials.credentials).key
        claims = jwt.decode(credentials.credentials, key, algorithms=["RS256"], audience=AUDIENCE, issuer=f"https://{DOMAIN}/")
        event(operation="auth.success", request_id=getattr(request.state, "request_id", None), subject=claims.get("sub"))
        return claims
    except Exception as exc:
        # Registrar la clase del fallo ayuda a distinguir issuer/audience/firma/expiración
        # sin incluir nunca el bearer token en los logs.
        event("WARNING", operation="auth.rejected", request_id=getattr(request.state, "request_id", None), reason="invalid_token", error_type=type(exc).__name__, error=str(exc))
        raise HTTPException(401, "Token inválido o caducado", headers={"WWW-Authenticate": "Bearer"})

def require(permission):
    def check(user=Depends(principal)):
        permissions = user.get("permissions", [])
        if not permissions:
            scope = user.get("scope", "")
            permissions = scope.split() if isinstance(scope, str) else scope
        if permission not in permissions:
            event("WARNING", operation="auth.denied", subject=user.get("sub"), required_permission=permission)
            raise HTTPException(403, "No tiene permisos para esta operación")
        return user
    return check

read_user = require("catalog:read")
write_user = require("catalog:write")
