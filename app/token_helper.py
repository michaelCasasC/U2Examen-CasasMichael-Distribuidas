"""Solicita un access token M2M de solo lectura a Auth0 y lo imprime para Postman."""
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import jwt


def main():
    domain = os.getenv("AUTH0_DOMAIN", "").strip().removeprefix("https://").rstrip("/")
    audience = os.getenv("AUTH0_AUDIENCE", "").strip()
    client_id = os.getenv("AUTH0_M2M_CLIENT_ID", "").strip()
    client_secret = os.getenv("AUTH0_M2M_CLIENT_SECRET", "").strip()
    missing = [name for name, value in {
        "AUTH0_DOMAIN": domain,
        "AUTH0_AUDIENCE": audience,
        "AUTH0_M2M_CLIENT_ID": client_id,
        "AUTH0_M2M_CLIENT_SECRET": client_secret,
    }.items() if not value]
    if missing:
        sys.exit("Faltan en .env: " + ", ".join(missing))

    payload = json.dumps({
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "audience": audience,
    }).encode("utf-8")
    request = Request(
        f"https://{domain}/oauth/token",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=25) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # No imprimir request/body para evitar filtrar client_secret.
        sys.exit(f"Auth0 rechazó la solicitud (HTTP {exc.code}). Revisa la autorización M2M, audience y permisos.")
    except URLError as exc:
        sys.exit(f"No se pudo conectar con Auth0: {exc.reason}")

    token = result.get("access_token", "")
    if not token:
        sys.exit("Auth0 no devolvió un access_token.")
    try:
        claims = jwt.decode(token, options={"verify_signature": False, "verify_exp": False, "verify_aud": False})
    except jwt.PyJWTError:
        sys.exit("Auth0 devolvió un token que no tiene formato JWT.")

    permissions = claims.get("permissions", [])
    if not permissions:
        scope = claims.get("scope", "")
        permissions = scope.split() if isinstance(scope, str) else scope
    if "catalog:read" not in permissions:
        sys.exit("El token M2M no incluye catalog:read. Autoriza ese permiso para la aplicación en Auth0.")
    if "catalog:write" in permissions:
        sys.exit("El token también incluye catalog:write; quítalo para que la prueba resulte 403.")

    # Única salida estándar: valor para pegar en Postman, sin el prefijo Bearer.
    print(token)


if __name__ == "__main__":
    main()
