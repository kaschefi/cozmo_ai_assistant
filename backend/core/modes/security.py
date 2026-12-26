"""Authentication and client-IP helpers shared across MoKa Web API routers."""

import os

from fastapi import HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-Moka-Token", auto_error=False)


def get_client_ip(request: Request) -> str:
    """Extract real client IP. Only trusts X-Forwarded-For when TRUST_PROXY_HEADERS=true."""
    trust_proxy = os.getenv("TRUST_PROXY_HEADERS", "false").lower() in ("true", "1")
    if trust_proxy:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


def is_local_request(client_ip: str) -> bool:
    if client_ip in ("127.0.0.1", "::1", "localhost"):
        return True
    allow_docker_bypass = os.getenv("ALLOW_LOCAL_DOCKER_BYPASS", "false").lower() in ("true", "1")
    if allow_docker_bypass and (
        client_ip.startswith("172.")
        or client_ip.startswith("192.168.")
        or client_ip == "10.0.2.2"
    ):
        return True
    return False


async def verify_moka_token(request: Request, token: str = Security(api_key_header)):
    # Localhost automatic bypass
    client_ip = get_client_ip(request)
    if is_local_request(client_ip):
        return token or os.getenv("MOKA_ADMIN_TOKEN") or "local-bypass"

    expected_token = os.getenv("MOKA_ADMIN_TOKEN")
    if not expected_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: MoKa Admin Token is unconfigured.",
        )
    if not token or token != expected_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Invalid or missing X-Moka-Token header.",
        )
    return token
