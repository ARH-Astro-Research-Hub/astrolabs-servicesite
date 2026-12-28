"""Google sign-in against an in-memory database; token verification is mocked."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import get_session
from app.main import app
from app.models.entities import Base, Credential, LoginSession, User

VERIFY = "app.controllers.auth.router.id_token.verify_oauth2_token"
CLAIMS = {"email": "Person@Example.com", "email_verified": True}
PASSWORD = {"email": "person@example.com", "password": "eight ch"}


@pytest.fixture
def database(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client")
    # Requests run in worker threads, which share the one in-memory connection.
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    tables = [model.__table__ for model in (User, Credential, LoginSession)]
    Base.metadata.create_all(engine, tables=tables)

    def session():
        with Session(engine) as value:
            yield value

    app.dependency_overrides[get_session] = session
    yield engine
    app.dependency_overrides.pop(get_session, None)


def client():
    return TestClient(app, base_url="https://testserver")


def count(engine, model):
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(model))


def sign_in(value, claims=CLAIMS):
    with patch(VERIFY, return_value=claims) as verify:
        response = value.post("/api/v1/auth/google", json={"credential": "token"})
    assert verify.call_args.args[0] == "token"
    assert verify.call_args.args[2] == "test-client"
    return response


def test_new_then_existing_google_user(database):
    first = client()
    response = sign_in(first)
    assert response.status_code == 200, response.text
    assert response.json() == {"signed_in": True}
    cookie = response.headers["set-cookie"]
    assert "astra_session=" in cookie and "HttpOnly" in cookie
    assert sign_in(client()).status_code == 200
    assert count(database, User) == 1
    assert count(database, LoginSession) == 2
    with Session(database) as session:
        account = session.scalar(select(Credential))
        assert account.email == "person@example.com"
        assert account.password_hash is None
    # A Google-only account rejects password login instead of crashing.
    assert client().post("/api/v1/auth/login", json=PASSWORD).status_code == 401


def test_linking_removes_the_unverified_password_and_sessions(database):
    earlier = client()
    assert earlier.post("/api/v1/auth/register", json=PASSWORD).status_code == 201
    assert sign_in(client()).status_code == 200
    assert count(database, User) == 1
    assert count(database, LoginSession) == 1  # only the Google session remains
    assert client().post("/api/v1/auth/login", json=PASSWORD).status_code == 401


@pytest.mark.parametrize(
    "outcome",
    [
        {"side_effect": ValueError("bad token")},
        {"return_value": {"email": "person@example.com", "email_verified": False}},
        {"return_value": {"email": "person@example.com", "email_verified": "true"}},
    ],
)
def test_unverifiable_token_is_rejected(database, outcome):
    with patch(VERIFY, **outcome):
        response = client().post("/api/v1/auth/google", json={"credential": "token"})
    assert response.status_code == 401
    assert "set-cookie" not in response.headers
    assert count(database, User) == 0


def test_missing_client_id_never_verifies(database, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID")
    with patch(VERIFY) as verify:
        response = client().post("/api/v1/auth/google", json={"credential": "token"})
    assert response.status_code == 503
    verify.assert_not_called()
