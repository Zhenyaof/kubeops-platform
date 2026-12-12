import hmac
import logging

from fastapi import Depends, FastAPI, HTTPException, Request, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader

from app.api.pagination import CONTINUE_HEADER
from app.core.config import Settings, get_settings
from app.core.request_logging import REQUEST_ID_HEADER


logger = logging.getLogger(__name__)

API_KEY_HEADER = "X-API-Key"

api_key_header = APIKeyHeader(
    name=API_KEY_HEADER,
    auto_error=False,
    description="API key, required when KUBEOPS_AUTH_ENABLED is true"
)


def is_valid_key(api_key: str, valid_keys: list[str]):
    # Compare against every key in constant time, so the response time
    # does not reveal how much of a key was right
    matched = False

    for key in valid_keys:
        matched |= hmac.compare_digest(api_key.encode(), key.encode())

    return matched


def require_api_key(
    request: Request,
    api_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_settings)
):
    if not settings.auth_enabled:
        return

    if api_key and is_valid_key(api_key, settings.api_key_list):
        return

    client_host = request.client.host if request.client else "unknown"
    logger.warning("Rejected request without a valid API key from %s", client_host)

    raise HTTPException(
        status_code=401,
        detail="Missing or invalid API key",
        headers={"WWW-Authenticate": "ApiKey"}
    )


def add_cors(app: FastAPI, settings: Settings):
    origins = settings.cors_origin_list

    if not origins:
        return

    # Read-only API: browsers may only send GET with the API key header
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET"],
        allow_headers=[API_KEY_HEADER, REQUEST_ID_HEADER],
        expose_headers=[CONTINUE_HEADER, REQUEST_ID_HEADER],
        allow_credentials=False
    )
