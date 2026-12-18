from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import sqlite3
import uuid

import jwt
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pymongo.errors import DuplicateKeyError
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from app.contracts.auth import AuthStatus, AuthenticatedUser, LoginRequest, LoginResponse, SignUpRequest
from app.core.config import settings
from app.core.db import Col, get_db, ensure_indexes
from app.core.errors import AppError
from app.core.workspace import DEMO_WORKSPACE, use_workspace
from app.seed.loader import load_seed
from app.services.ledger import initialize_seeded_ledger

router = APIRouter(prefix="/auth", tags=["authentication"])
TOKEN_TTL_SECONDS = 8 * 60 * 60
PASSWORD_HASH_ITERATIONS = 310_000
PUBLIC_PATHS = {
    "/api/health",
    "/api/auth/status",
    "/api/auth/login",
    "/api/auth/signup",
    "/api/auth/demo",
    "/api/docs",
    "/api/openapi.json",
    "/api/redoc",
}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = encoded_hash.split("$", 3)
        iterations = int(rounds)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False
    if algorithm != "pbkdf2_sha256" or not 100_000 <= iterations <= 1_000_000:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return secrets.compare_digest(actual, expected)


def issue_token(subject: str, email: str | None, mode: str) -> str:
    if not settings.auth_jwt_secret:
        raise RuntimeError("AUTH_JWT_SECRET is required to issue authentication tokens.")
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": subject,
            "email": email,
            "mode": mode,
            "iat": now,
            "exp": now + timedelta(seconds=TOKEN_TTL_SECONDS),
        },
        settings.auth_jwt_secret,
        algorithm="HS256",
    )


def decode_token(token: str) -> dict | None:
    if not settings.auth_jwt_secret:
        return None
    try:
        claims = jwt.decode(
            token,
            settings.auth_jwt_secret,
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp", "mode"]},
        )
    except jwt.InvalidTokenError:
        return None
    mode, subject = claims.get("mode"), claims.get("sub")
    if mode == "demo" and subject == DEMO_WORKSPACE:
        return claims
    if mode == "account" and isinstance(subject, str) and len(subject) == 32 and all(
        char in "0123456789abcdef" for char in subject
    ):
        return claims
    return None


def authorization_claims(authorization: str) -> dict | None:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return decode_token(token.strip())


async def _provision_workspace(user_id: str) -> None:
    with use_workspace(user_id):
        await ensure_indexes()
        await load_seed()
        if settings.database_backend == "sqlite":
            await initialize_seeded_ledger()


@router.get("/status", response_model=AuthStatus)
async def auth_status():
    return AuthStatus(enabled=settings.auth_enabled, demo_available=True)


@router.post("/signup", response_model=LoginResponse, status_code=201)
async def signup(body: SignUpRequest):
    if not settings.auth_enabled:
        raise AppError(404, "auth_disabled", "Account sign-up is not enabled.")

    email = str(body.email).strip().lower()
    email_id = hashlib.sha256(email.encode("utf-8")).hexdigest()
    db = get_db()
    if await db[Col.USERS].find_one({"email": email}):
        raise AppError(409, "account_exists", "An account with this email already exists. Sign in instead.")

    user_id = uuid.uuid4().hex
    password_hash = await run_in_threadpool(hash_password, body.password)
    try:
        await db[Col.USERS].insert_one({
            "id": email_id,
            "user_id": user_id,
            "email": email,
            "password_hash": password_hash,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    except (DuplicateKeyError, sqlite3.IntegrityError) as exc:
        raise AppError(409, "account_exists", "An account with this email already exists. Sign in instead.") from exc

    try:
        await _provision_workspace(user_id)
    except Exception:
        await db[Col.USERS].delete_one({"id": email_id})
        raise
    return LoginResponse(
        access_token=issue_token(user_id, email, "account"),
        expires_in=TOKEN_TTL_SECONDS,
        mode="account",
    )


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest):
    if not settings.auth_enabled:
        raise AppError(404, "auth_disabled", "Account sign-in is not enabled.")
    email = str(body.email).strip().lower()
    user = await get_db()[Col.USERS].find_one({"email": email})
    if not user or not await run_in_threadpool(verify_password, body.password, user.get("password_hash", "")):
        raise AppError(401, "invalid_credentials", "Email or password is incorrect.")
    return LoginResponse(
        access_token=issue_token(user["user_id"], user["email"], "account"),
        expires_in=TOKEN_TTL_SECONDS,
        mode="account",
    )


@router.post("/demo", response_model=LoginResponse)
async def continue_with_demo():
    return LoginResponse(
        access_token=issue_token(DEMO_WORKSPACE, None, "demo"),
        expires_in=TOKEN_TTL_SECONDS,
        mode="demo",
    )


@router.get("/me", response_model=AuthenticatedUser)
async def current_user(request: Request):
    claims = request.scope.get("state", {}).get("auth_claims")
    if not claims:
        raise AppError(401, "unauthorized", "Sign in to continue.")
    return AuthenticatedUser(email=claims.get("email"), mode=claims["mode"])


class AuthenticationMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive=receive)
        if (
            not settings.auth_enabled
            or request.method == "OPTIONS"
            or request.url.path in PUBLIC_PATHS
        ):
            await self.app(scope, receive, send)
            return

        claims = authorization_claims(request.headers.get("authorization", ""))
        if not claims:
            response = JSONResponse(
                status_code=401,
                content={
                    "error": {
                        "code": "unauthorized",
                        "message": "Sign in to continue.",
                        "details": None,
                        "request_id": None,
                    }
                },
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        workspace_id = DEMO_WORKSPACE if claims["mode"] == "demo" else claims["sub"]
        if claims["mode"] == "demo" and request.method not in ("GET", "HEAD"):
            response = JSONResponse(
                status_code=403,
                content={
                    "error": {
                        "code": "demo_read_only",
                        "message": "The public demo is read-only. Create an account to make changes.",
                        "details": None,
                        "request_id": None,
                    }
                },
            )
            await response(scope, receive, send)
            return

        scope.setdefault("state", {})["auth_claims"] = claims
        with use_workspace(workspace_id):
            await self.app(scope, receive, send)
