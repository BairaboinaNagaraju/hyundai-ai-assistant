
from functools import lru_cache

import jwt
from jwt import PyJWKClient, InvalidTokenError

from fastapi import Header, HTTPException
from .config import settings


@lru_cache(maxsize=1)
def get_jwks_client():
    url = (
        settings.SUPABASE_URL.rstrip("/")
        + "/auth/v1/.well-known/jwks.json"
    )
    return PyJWKClient(url)


def current_user(
    authorization: str | None = Header(default=None)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")

    token = authorization.split(" ", 1)[1]

    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")

        if algorithm == "ES256":
            signing_key = (
                get_jwks_client()
                .get_signing_key_from_jwt(token)
                .key
            )

            payload = jwt.decode(
                token,
                signing_key,
                algorithms=["ES256"],
                options={"verify_aud": False}
            )

        elif algorithm == "HS256":
            secret = settings.SUPABASE_JWT_SECRET

            if not secret:
                raise HTTPException(
                    500, "Legacy JWT secret not configured"
                )

            payload = jwt.decode(
                token,
                secret,
                algorithms=["HS256"],
                options={"verify_aud": False}
            )

        else:
            raise HTTPException(401, "Unsupported token algorithm")

        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(401, "Invalid user session")

        return {
            "id": user_id,
            "email": payload.get("email", "")
        }

    except InvalidTokenError:
        raise HTTPException(401, "Invalid or expired session")

    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(401, "Authentication verification failed")
