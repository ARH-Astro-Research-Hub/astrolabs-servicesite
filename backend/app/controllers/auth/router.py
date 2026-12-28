import os
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, SecretStr, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.entities import Credential, LoginSession, User

router = APIRouter(prefix="/api/v1/auth", tags=["Accounts"])
Database = Annotated[Session, Depends(get_session)]
hashes = PasswordHash.recommended()
dummy_hash = hashes.hash(secrets.token_urlsafe(32))
COOKIE = "astra_session"
LIFETIME = timedelta(days=7)


class Login(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=256)


class Registration(Login):
    password: SecretStr = Field(min_length=8, max_length=256)


class GoogleSignIn(BaseModel):
    credential: str = Field(min_length=1, max_length=8192)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def require_user(request: Request, session: Database) -> UUID:
    token = request.cookies.get(COOKIE)
    if token:
        with session.begin():
            owner = session.scalar(
                select(LoginSession.user_id).where(
                    LoginSession.token_hash == token_hash(token),
                    LoginSession.expires_at > datetime.now(timezone.utc),
                )
            )
        if owner:
            return owner
    raise HTTPException(401, "Sign in to access your profiles.")


def start_session(session, user_id, request, response):
    now = datetime.now(timezone.utc)
    token = secrets.token_urlsafe(32)
    session.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    session.add(
        LoginSession(
            user_id=user_id, token_hash=token_hash(token), expires_at=now + LIFETIME
        )
    )
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="strict",
        path="/api/v1",
        secure=(
            os.getenv("ASTRA_HTTPS_ONLY") == "1"
            or request.url.scheme == "https"
            or request.url.hostname not in {"localhost", "127.0.0.1", "::1"}
        ),
        max_age=int(LIFETIME.total_seconds()),
    )


@router.post("/register", status_code=201)
def register(
    payload: Registration, session: Database, request: Request, response: Response
):
    credential_hash = hashes.hash(payload.password.get_secret_value())
    try:
        with session.begin():
            user = User()
            session.add(user)
            session.flush()
            session.add(
                Credential(
                    user_id=user.id,
                    email=payload.email.lower(),
                    password_hash=credential_hash,
                )
            )
            session.flush()
            start_session(session, user.id, request, response)
    except IntegrityError:
        raise HTTPException(
            409, "Unable to create this account. Try signing in."
        ) from None
    return {"signed_in": True}


@router.post("/login")
def login(payload: Login, session: Database, request: Request, response: Response):
    now = datetime.now(timezone.utc)
    with session.begin():
        account = session.scalar(
            select(Credential)
            .where(Credential.email == payload.email.lower())
            .with_for_update()
        )
        if account and account.blocked_until and account.blocked_until > now:
            raise HTTPException(429, "Too many attempts. Try again in 10 minutes.")
        # Google-only accounts have no password; verify the dummy so timing matches.
        stored_hash = account.password_hash if account else None
        valid = hashes.verify(
            payload.password.get_secret_value(), stored_hash or dummy_hash
        )
        if stored_hash and valid:
            account.failures = 0
            account.blocked_until = None
            start_session(session, account.user_id, request, response)
            return {"signed_in": True}
        if account:
            account.failures += 1
            if account.failures >= 8:
                account.failures = 0
                account.blocked_until = now + timedelta(minutes=10)
    raise HTTPException(401, "Check your email and password.")


def verified_google_email(credential: str) -> str:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    # An empty audience would accept tokens issued to any application.
    if not client_id:
        raise HTTPException(503, "Google sign-in is not configured.")
    rejected = HTTPException(401, "Google sign-in could not be verified.")
    try:
        claims = id_token.verify_oauth2_token(
            credential, google_requests.Request(), client_id
        )
    except TransportError:
        raise HTTPException(503, "Google sign-in is temporarily unavailable.") from None
    except (ValueError, GoogleAuthError):
        raise rejected from None
    email = claims.get("email")
    if claims.get("email_verified") is not True or not email:
        raise rejected
    return email.lower()


@router.post("/google")
def google_sign_in(
    payload: GoogleSignIn, session: Database, request: Request, response: Response
):
    email = verified_google_email(payload.credential)
    try:
        with session.begin():
            account = session.scalar(
                select(Credential).where(Credential.email == email).with_for_update()
            )
            if account is None:
                user = User()
                session.add(user)
                session.flush()
                account = Credential(user_id=user.id, email=email)
                session.add(account)
            elif account.password_hash:
                # Registration never proved who owns this address, Google just did:
                # drop the earlier password and sessions so nobody else keeps access.
                account.password_hash = None
                session.execute(
                    delete(LoginSession).where(LoginSession.user_id == account.user_id)
                )
            account.failures = 0
            account.blocked_until = None
            session.flush()
            start_session(session, account.user_id, request, response)
    except IntegrityError:
        raise HTTPException(409, "Unable to sign in. Please try again.") from None
    return {"signed_in": True}


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, session: Database):
    token = request.cookies.get(COOKIE)
    if token:
        with session.begin():
            session.execute(
                delete(LoginSession).where(LoginSession.token_hash == token_hash(token))
            )
    response.delete_cookie(COOKIE, path="/api/v1")
