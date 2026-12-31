import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(settings, "jwt_secret_key", "test-secret-key-is-32-bytes-minimum")
    monkeypatch.setattr(settings, "login_lockout_attempts", 2)

    def override_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_auth_register_login_me_rotate_and_logout_refresh(client):
    created = client.post(
        "/api/v1/auth/register",
        json={"email": " Student@Example.test ", "password": "long-password-123"},
    )
    assert created.status_code == 201
    assert created.json()["email"] == "student@example.test"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "student@example.test", "password": "long-password-123"},
    )
    assert login.status_code == 200
    tokens = login.json()
    assert tokens["access_token"]
    assert tokens["refresh_token"]

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "student@example.test"

    rotated = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert rotated.status_code == 200
    assert rotated.json()["refresh_token"] != tokens["refresh_token"]
    assert client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    ).status_code == 401

    logout = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {rotated.json()['access_token']}"},
        json={"refresh_token": rotated.json()["refresh_token"]},
    )
    assert logout.status_code == 200
    assert client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": rotated.json()["refresh_token"]},
    ).status_code == 401


def test_login_lockout_after_repeated_bad_passwords(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "locked@example.test", "password": "long-password-123"},
    )
    for _ in range(2):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "locked@example.test", "password": "wrong-password"},
        )
        assert response.status_code == 401
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "locked@example.test", "password": "long-password-123"},
    )
    assert locked.status_code == 429
