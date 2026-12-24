from datetime import timedelta
from types import SimpleNamespace

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AdminUser
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole
from app.services import auth_service

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"

PASSWORD = "Stockwise123"


def register_payload(email: str = "staff@example.com", **extra) -> dict:
    return {
        "full_name": "Test Staff",
        "email": email,
        "password": PASSWORD,
        **extra,
    }


def register_and_login(client: TestClient, email: str = "staff@example.com") -> str:
    response = client.post(REGISTER_URL, json=register_payload(email))
    assert response.status_code == 201
    login = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert login.status_code == 200
    return login.json()["access_token"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --- Registration ---


def test_register_success(client: TestClient) -> None:
    response = client.post(REGISTER_URL, json=register_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["full_name"] == "Test Staff"
    assert body["email"] == "staff@example.com"
    assert body["role"] == "STAFF"
    assert body["is_active"] is True
    assert "id" in body and "created_at" in body
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_stores_argon2_hash_not_plain_password(
    client: TestClient, db_session: Session
) -> None:
    response = client.post(REGISTER_URL, json=register_payload())
    assert response.status_code == 201

    user = db_session.scalar(select(User).where(User.email == "staff@example.com"))
    assert user is not None
    assert user.hashed_password != PASSWORD
    assert user.hashed_password.startswith("$argon2")


def test_register_duplicate_email_rejected(client: TestClient) -> None:
    first = client.post(REGISTER_URL, json=register_payload("dup@example.com"))
    assert first.status_code == 201

    second = client.post(REGISTER_URL, json=register_payload("DUP@Example.com"))
    assert second.status_code == 409


def test_register_cannot_set_role(client: TestClient, db_session: Session) -> None:
    response = client.post(
        REGISTER_URL, json=register_payload("boss@example.com", role="ADMIN")
    )

    assert response.status_code == 422
    count = db_session.scalar(
        select(func.count()).select_from(User).where(User.email == "boss@example.com")
    )
    assert count == 0


def test_register_validates_email_and_password(client: TestClient) -> None:
    bad_email = client.post(REGISTER_URL, json=register_payload("not-an-email"))
    assert bad_email.status_code == 422

    short_password = client.post(
        REGISTER_URL, json=register_payload("short@example.com", password="Ab1")
    )
    assert short_password.status_code == 422

    no_digit = client.post(
        REGISTER_URL, json=register_payload("nodigit@example.com", password="onlyletters")
    )
    assert no_digit.status_code == 422


def test_register_enabled_by_config_creates_account(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "true")
    get_settings.cache_clear()

    response = client.post(REGISTER_URL, json=register_payload("open@example.com"))

    assert response.status_code == 201
    assert response.json()["role"] == "STAFF"


def test_register_disabled_returns_403_and_creates_no_user(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "false")
    get_settings.cache_clear()

    response = client.post(
        REGISTER_URL, json=register_payload("closed@example.com")
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Public registration is disabled."
    count = db_session.scalar(
        select(func.count())
        .select_from(User)
        .where(User.email == "closed@example.com")
    )
    assert count == 0


def test_register_disabled_by_default_in_production(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("CORS_ORIGINS", "https://stockwise.example.com")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.delenv("ALLOW_PUBLIC_REGISTRATION", raising=False)
    get_settings.cache_clear()

    response = client.post(REGISTER_URL, json=register_payload("prod@example.com"))

    assert response.status_code == 403
    assert response.json()["detail"] == "Public registration is disabled."


def test_admin_user_management_unaffected_when_registration_disabled(
    client: TestClient,
    admin_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "false")
    get_settings.cache_clear()

    response = client.post(
        "/api/v1/users",
        json={
            "full_name": "Created By Admin",
            "email": "admin-created@example.com",
            "password": PASSWORD,
        },
        headers=admin_headers,
    )

    assert response.status_code == 201
    assert response.json()["role"] == "STAFF"


def test_production_always_rejects_registration_even_if_flag_is_true(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth_service,
        "get_settings",
        lambda: SimpleNamespace(is_production=True, ALLOW_PUBLIC_REGISTRATION=True),
    )

    response = client.post(
        REGISTER_URL, json=register_payload("prod-open@example.com")
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Public registration is disabled."
    count = db_session.scalar(
        select(func.count())
        .select_from(User)
        .where(User.email == "prod-open@example.com")
    )
    assert count == 0


def test_admin_created_staff_still_works_in_production(
    client: TestClient,
    admin_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("CORS_ORIGINS", "https://stockwise.example.com")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "false")
    get_settings.cache_clear()

    response = client.post(
        "/api/v1/users",
        json={
            "full_name": "Production Staff",
            "email": "prod.staff@example.com",
            "password": PASSWORD,
        },
        headers=admin_headers,
    )

    assert response.status_code == 201
    assert response.json()["role"] == "STAFF"


# --- Login ---


def test_login_success_returns_jwt_with_claims(client: TestClient) -> None:
    client.post(REGISTER_URL, json=register_payload())
    response = client.post(
        LOGIN_URL, json={"email": "staff@example.com", "password": PASSWORD}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    settings = get_settings()
    assert body["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    payload = jwt.decode(
        body["access_token"],
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )
    assert payload["sub"].isdigit()
    assert payload["role"] == "STAFF"
    assert payload["exp"] - payload["iat"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


def test_login_wrong_password_rejected(client: TestClient) -> None:
    client.post(REGISTER_URL, json=register_payload())
    response = client.post(
        LOGIN_URL, json={"email": "staff@example.com", "password": "WrongPass123"}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."


def test_login_unknown_email_gives_same_message(client: TestClient) -> None:
    response = client.post(
        LOGIN_URL, json={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."


# --- Current user / token checks ---


def test_me_with_valid_token(client: TestClient) -> None:
    token = register_and_login(client)
    response = client.get(ME_URL, headers=auth_header(token))

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "staff@example.com"
    assert body["role"] == "STAFF"
    assert "hashed_password" not in body


def test_me_without_token_rejected(client: TestClient) -> None:
    response = client.get(ME_URL)
    assert response.status_code == 401


def test_me_with_invalid_token_rejected(client: TestClient) -> None:
    response = client.get(ME_URL, headers=auth_header("not-a-valid-token"))
    assert response.status_code == 401


def test_me_with_wrong_signature_rejected(client: TestClient) -> None:
    token = register_and_login(client)
    forged = jwt.encode(
        {"sub": "1", "role": "ADMIN", "type": "access", "exp": 9999999999},
        "some-other-secret-that-is-long-enough-for-hs256",
        algorithm="HS256",
    )
    response = client.get(ME_URL, headers=auth_header(forged))
    assert response.status_code == 401
    # The real token still works.
    assert client.get(ME_URL, headers=auth_header(token)).status_code == 200


def test_me_with_expired_token_rejected(client: TestClient) -> None:
    client.post(REGISTER_URL, json=register_payload())
    login = client.post(
        LOGIN_URL, json={"email": "staff@example.com", "password": PASSWORD}
    )
    user_id = client.get(ME_URL, headers=auth_header(login.json()["access_token"])).json()["id"]

    expired = create_access_token(
        subject=user_id, role="STAFF", expires_delta=timedelta(seconds=-5)
    )
    response = client.get(ME_URL, headers=auth_header(expired))
    assert response.status_code == 401


def test_me_with_inactive_user_rejected(client: TestClient, db_session: Session) -> None:
    token = register_and_login(client)

    user = db_session.scalar(select(User).where(User.email == "staff@example.com"))
    user.is_active = False
    db_session.commit()

    assert client.get(ME_URL, headers=auth_header(token)).status_code == 401
    login = client.post(
        LOGIN_URL, json={"email": "staff@example.com", "password": PASSWORD}
    )
    assert login.status_code == 401


def test_me_with_token_for_missing_user_rejected(client: TestClient) -> None:
    token = create_access_token(subject=999999, role="STAFF")
    response = client.get(ME_URL, headers=auth_header(token))
    assert response.status_code == 401


# --- Role dependency ---


@pytest.fixture()
def role_client(db_session: Session) -> TestClient:
    """Small test app with an ADMIN-only route, using the real dependencies."""
    role_app = FastAPI()

    @role_app.get("/admin-area")
    def admin_area(admin: AdminUser) -> dict:
        return {"admin": admin.email}

    def override_get_db():
        yield db_session

    role_app.dependency_overrides[get_db] = override_get_db
    return TestClient(role_app)


def _create_user(db_session: Session, email: str, role: UserRole) -> User:
    user = User(
        full_name="Role Test",
        email=email,
        hashed_password=hash_password(PASSWORD),
        role=role,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_admin_dependency_blocks_staff(role_client: TestClient, db_session: Session) -> None:
    staff = _create_user(db_session, "staff-role@example.com", UserRole.STAFF)
    token = create_access_token(subject=staff.id, role=staff.role.value)

    response = role_client.get("/admin-area", headers=auth_header(token))
    assert response.status_code == 403
    assert response.json()["detail"] == "Admin access is required."


def test_admin_dependency_allows_admin(role_client: TestClient, db_session: Session) -> None:
    admin = _create_user(db_session, "admin-role@example.com", UserRole.ADMIN)
    token = create_access_token(subject=admin.id, role=admin.role.value)

    response = role_client.get("/admin-area", headers=auth_header(token))
    assert response.status_code == 200
    assert response.json()["admin"] == "admin-role@example.com"


def test_admin_dependency_requires_login(role_client: TestClient) -> None:
    response = role_client.get("/admin-area")
    assert response.status_code == 401
