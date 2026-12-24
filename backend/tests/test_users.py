from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import cli
from app.core.config import get_settings
from app.models.user import User, UserRole
from app.schemas.user import UserRoleUpdate, UserStatusUpdate
from app.services import user_service

USERS_URL = "/api/v1/users"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"

PASSWORD = "Stockwise123"
USER_FIELDS = {"id", "full_name", "email", "role", "is_active", "created_at"}
SENSITIVE_KEYS = {"password", "hashed_password", "access_token", "token"}


def user_payload(
    email: str = "new.staff@example.com",
    full_name: str = "New Staff",
    **extra,
) -> dict:
    return {
        "full_name": full_name,
        "email": email,
        "password": PASSWORD,
        **extra,
    }


def create_user(
    client: TestClient,
    admin_headers: dict,
    email: str,
    full_name: str = "Created Staff",
) -> dict:
    response = client.post(
        USERS_URL,
        json=user_payload(email, full_name),
        headers=admin_headers,
    )
    assert response.status_code == 201
    return response.json()


def assert_safe_user(body: dict) -> None:
    assert set(body) == USER_FIELDS
    assert all(key not in body for key in SENSITIVE_KEYS)


def login(client: TestClient, email: str, password: str = PASSWORD) -> int:
    response = client.post(LOGIN_URL, json={"email": email, "password": password})
    return response.status_code


# --- Access control ---


def test_user_endpoints_require_authentication(
    client: TestClient, admin_user: User
) -> None:
    assert client.get(USERS_URL).status_code == 401
    assert client.get(f"{USERS_URL}/{admin_user.id}").status_code == 401
    assert client.post(USERS_URL, json=user_payload()).status_code == 401
    assert (
        client.patch(
            f"{USERS_URL}/{admin_user.id}", json={"full_name": "No Auth"}
        ).status_code
        == 401
    )
    assert (
        client.patch(
            f"{USERS_URL}/{admin_user.id}/status", json={"is_active": False}
        ).status_code
        == 401
    )
    assert (
        client.patch(
            f"{USERS_URL}/{admin_user.id}/role", json={"role": "STAFF"}
        ).status_code
        == 401
    )


def test_staff_cannot_access_user_management(
    client: TestClient, admin_user: User, staff_headers: dict
) -> None:
    responses = [
        client.get(USERS_URL, headers=staff_headers),
        client.get(f"{USERS_URL}/{admin_user.id}", headers=staff_headers),
        client.post(USERS_URL, json=user_payload(), headers=staff_headers),
        client.patch(
            f"{USERS_URL}/{admin_user.id}",
            json={"full_name": "Nope"},
            headers=staff_headers,
        ),
        client.patch(
            f"{USERS_URL}/{admin_user.id}/status",
            json={"is_active": False},
            headers=staff_headers,
        ),
        client.patch(
            f"{USERS_URL}/{admin_user.id}/role",
            json={"role": "STAFF"},
            headers=staff_headers,
        ),
    ]
    for response in responses:
        assert response.status_code == 403
        assert response.json()["detail"] == "Admin access is required."


# --- Create ---


def test_admin_can_create_staff_user(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    response = client.post(
        USERS_URL,
        json={
            "full_name": "  New   Staff  ",
            "email": " New.Staff@Example.com ",
            "password": PASSWORD,
        },
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert_safe_user(body)
    assert body["full_name"] == "New Staff"
    assert body["email"] == "new.staff@example.com"
    assert body["role"] == "STAFF"
    assert body["is_active"] is True
    assert "argon2" not in response.text

    stored = db_session.scalar(
        select(User).where(User.email == "new.staff@example.com")
    )
    assert stored is not None
    assert stored.hashed_password != PASSWORD
    assert stored.hashed_password.startswith("$argon2")

    assert login(client, "new.staff@example.com") == 200


def test_create_user_validation_and_role_rejection(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    bad_payloads = [
        user_payload("not-an-email"),
        user_payload("short@example.com", password="Ab1"),
        user_payload("nodigit@example.com", password="onlyletters"),
        user_payload("blank@example.com", full_name="   "),
        user_payload("long@example.com", full_name="x" * 151),
        user_payload("role@example.com", role="ADMIN"),
        user_payload("active@example.com", is_active=False),
        user_payload("hash@example.com", hashed_password="x"),
        user_payload("extra@example.com", unknown="nope"),
    ]
    for payload in bad_payloads:
        response = client.post(USERS_URL, json=payload, headers=admin_headers)
        assert response.status_code == 422, payload

    count = db_session.scalar(
        select(func.count()).select_from(User).where(User.email != "admin@example.com")
    )
    assert count == 0


def test_create_user_rejects_duplicate_email_case_insensitive(
    client: TestClient, admin_headers: dict
) -> None:
    duplicate = client.post(
        USERS_URL,
        json=user_payload("ADMIN@Example.com"),
        headers=admin_headers,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "An account with this email already exists."

    first = create_user(client, admin_headers, "dup@example.com")
    assert first["email"] == "dup@example.com"
    second = client.post(
        USERS_URL, json=user_payload("DUP@example.com"), headers=admin_headers
    )
    assert second.status_code == 409


def test_create_user_returns_409_when_database_catches_race(
    client: TestClient,
    admin_headers: dict,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = create_user(client, admin_headers, "race@example.com")
    assert first["email"] == "race@example.com"

    monkeypatch.setattr(
        user_service, "_ensure_email_available", lambda *args, **kwargs: None
    )
    response = client.post(
        USERS_URL, json=user_payload("RACE@example.com"), headers=admin_headers
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "An account with this email already exists."

    count = db_session.scalar(
        select(func.count()).select_from(User).where(User.email == "race@example.com")
    )
    assert count == 1


# --- List ---


def test_list_users_pagination_search_and_filters(
    client: TestClient,
    admin_user: User,
    staff_user: User,
    admin_headers: dict,
) -> None:
    alice = create_user(client, admin_headers, "alice@example.com", "Alice Engineer")
    bob = create_user(client, admin_headers, "bob@example.com", "Bob Builder")
    carol = create_user(client, admin_headers, "carol@example.com", "Carol Admin")

    promoted = client.patch(
        f"{USERS_URL}/{carol['id']}/role",
        json={"role": "ADMIN"},
        headers=admin_headers,
    )
    assert promoted.status_code == 200
    deactivated = client.patch(
        f"{USERS_URL}/{bob['id']}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert deactivated.status_code == 200

    # Fixtures add Test Admin and Test Staff, so there are five users in total.
    page1 = client.get(
        USERS_URL, params={"page": 1, "page_size": 2}, headers=admin_headers
    ).json()
    assert page1["total"] == 5
    assert page1["pages"] == 3
    assert page1["page"] == 1
    assert page1["page_size"] == 2
    assert [item["full_name"] for item in page1["items"]] == [
        "Alice Engineer",
        "Bob Builder",
    ]
    for item in page1["items"]:
        assert_safe_user(item)

    page3 = client.get(
        USERS_URL, params={"page": 3, "page_size": 2}, headers=admin_headers
    ).json()
    assert [item["full_name"] for item in page3["items"]] == ["Test Staff"]

    beyond = client.get(
        USERS_URL, params={"page": 4, "page_size": 2}, headers=admin_headers
    ).json()
    assert beyond["items"] == []

    by_name = client.get(
        USERS_URL, params={"search": "alice"}, headers=admin_headers
    ).json()
    assert by_name["total"] == 1
    assert by_name["items"][0]["email"] == "alice@example.com"

    by_email = client.get(
        USERS_URL, params={"search": "bob@"}, headers=admin_headers
    ).json()
    assert by_email["total"] == 1
    assert by_email["items"][0]["id"] == bob["id"]

    admins = client.get(
        USERS_URL, params={"role": "ADMIN"}, headers=admin_headers
    ).json()
    assert admins["total"] == 2
    assert {item["id"] for item in admins["items"]} == {
        carol["id"],
        admin_user.id,
    }

    staff = client.get(
        USERS_URL, params={"role": "STAFF"}, headers=admin_headers
    ).json()
    assert staff["total"] == 3
    staff_fixture = client.get(
        USERS_URL, params={"search": "staff@example.com"}, headers=admin_headers
    ).json()["items"][0]
    assert {item["id"] for item in staff["items"]} == {
        alice["id"],
        bob["id"],
        staff_fixture["id"],
    }

    inactive = client.get(
        USERS_URL, params={"is_active": "false"}, headers=admin_headers
    ).json()
    assert inactive["total"] == 1
    assert inactive["items"][0]["id"] == bob["id"]

    active_staff = client.get(
        USERS_URL,
        params={"role": "STAFF", "is_active": "true"},
        headers=admin_headers,
    ).json()
    assert active_staff["total"] == 2

    combined = client.get(
        USERS_URL,
        params={"search": "bob", "role": "STAFF", "is_active": "false"},
        headers=admin_headers,
    ).json()
    assert combined["total"] == 1
    assert combined["items"][0]["id"] == bob["id"]

    none_found = client.get(
        USERS_URL, params={"search": "missing-user"}, headers=admin_headers
    ).json()
    assert none_found["total"] == 0
    assert none_found["items"] == []


def test_list_users_wildcard_search_is_literal(
    client: TestClient, admin_headers: dict
) -> None:
    create_user(client, admin_headers, "percent@example.com", "100% Staff")
    create_user(client, admin_headers, "plain@example.com", "Plain Staff")

    response = client.get(
        USERS_URL, params={"search": "100%"}, headers=admin_headers
    ).json()
    assert response["total"] == 1
    assert response["items"][0]["email"] == "percent@example.com"


def test_list_users_rejects_bad_query_values(
    client: TestClient, admin_headers: dict
) -> None:
    bad_params = [
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
        {"role": "SUPERUSER"},
        {"role": "admin"},
        {"is_active": "maybe"},
        {"search": "x" * 151},
    ]
    for params in bad_params:
        response = client.get(USERS_URL, params=params, headers=admin_headers)
        assert response.status_code == 422, params


# --- Read one ---


def test_get_user_detail_and_missing(
    client: TestClient, admin_headers: dict, staff_user: User
) -> None:
    response = client.get(f"{USERS_URL}/{staff_user.id}", headers=admin_headers)
    assert response.status_code == 200
    assert_safe_user(response.json())
    assert response.json()["email"] == "staff@example.com"

    missing = client.get(f"{USERS_URL}/999999", headers=admin_headers)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "User not found."


# --- Update ---


def test_admin_can_update_user_fields(
    client: TestClient, admin_headers: dict, staff_user: User
) -> None:
    response = client.patch(
        f"{USERS_URL}/{staff_user.id}",
        json={"full_name": "  Renamed   Staff  ", "email": " Renamed@Example.com "},
        headers=admin_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert_safe_user(body)
    assert body["full_name"] == "Renamed Staff"
    assert body["email"] == "renamed@example.com"
    assert body["role"] == "STAFF"
    assert body["is_active"] is True

    assert login(client, "renamed@example.com") == 200

    partial = client.patch(
        f"{USERS_URL}/{staff_user.id}",
        json={"full_name": "Only Name"},
        headers=admin_headers,
    )
    assert partial.status_code == 200
    assert partial.json()["full_name"] == "Only Name"
    assert partial.json()["email"] == "renamed@example.com"

    own_email = client.patch(
        f"{USERS_URL}/{staff_user.id}",
        json={"email": "RENAMED@example.com"},
        headers=admin_headers,
    )
    assert own_email.status_code == 200
    assert own_email.json()["email"] == "renamed@example.com"


def test_update_user_rejects_invalid_or_forbidden_changes(
    client: TestClient, admin_headers: dict, staff_user: User
) -> None:
    bad_payloads = [
        {},
        {"full_name": None},
        {"email": None},
        {"full_name": "   "},
        {"email": "not-an-email"},
        {"role": "ADMIN"},
        {"is_active": False},
        {"hashed_password": "x"},
        {"password": PASSWORD},
        {"unknown": "nope"},
    ]
    for payload in bad_payloads:
        response = client.patch(
            f"{USERS_URL}/{staff_user.id}", json=payload, headers=admin_headers
        )
        assert response.status_code == 422, payload

    missing = client.patch(
        f"{USERS_URL}/999999",
        json={"full_name": "Nobody"},
        headers=admin_headers,
    )
    assert missing.status_code == 404

    duplicate = client.patch(
        f"{USERS_URL}/{staff_user.id}",
        json={"email": "ADMIN@example.com"},
        headers=admin_headers,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "An account with this email already exists."


def test_update_user_returns_409_when_database_catches_race(
    client: TestClient,
    admin_headers: dict,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = create_user(client, admin_headers, "first@example.com", "First User")
    second = create_user(client, admin_headers, "second@example.com", "Second User")

    monkeypatch.setattr(
        user_service, "_ensure_email_available", lambda *args, **kwargs: None
    )
    response = client.patch(
        f"{USERS_URL}/{second['id']}",
        json={"email": " FIRST@example.com "},
        headers=admin_headers,
    )
    assert response.status_code == 409

    db_session.expire_all()
    stored = db_session.get(User, second["id"])
    assert stored is not None
    assert stored.email == "second@example.com"
    assert stored.full_name == "Second User"
    first_stored = db_session.get(User, first["id"])
    assert first_stored is not None
    assert first_stored.email == "first@example.com"


# --- Status ---


def test_admin_can_deactivate_and_reactivate_user(
    client: TestClient,
    admin_headers: dict,
    db_session: Session,
) -> None:
    created = create_user(client, admin_headers, "toggle@example.com", "Toggle User")
    user_id = created["id"]

    login_response = client.post(
        LOGIN_URL, json={"email": "toggle@example.com", "password": PASSWORD}
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get(ME_URL, headers=headers).status_code == 200

    deactivated = client.patch(
        f"{USERS_URL}/{user_id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert deactivated.status_code == 200
    assert_safe_user(deactivated.json())
    assert deactivated.json()["is_active"] is False

    login_after = client.post(
        LOGIN_URL, json={"email": "toggle@example.com", "password": PASSWORD}
    )
    assert login_after.status_code == 401
    assert login_after.json()["detail"] == "Incorrect email or password."
    assert client.get(ME_URL, headers=headers).status_code == 401

    db_session.expire_all()
    stored = db_session.get(User, user_id)
    assert stored is not None
    assert stored.is_active is False

    reactivated = client.patch(
        f"{USERS_URL}/{user_id}/status",
        json={"is_active": True},
        headers=admin_headers,
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True
    assert login(client, "toggle@example.com") == 200
    assert client.get(ME_URL, headers=headers).status_code == 200


def test_status_update_validation_and_missing_user(
    client: TestClient, admin_headers: dict, staff_user: User
) -> None:
    bad_payloads = [
        {},
        {"is_active": "false"},
        {"is_active": "true"},
        {"is_active": 0},
        {"is_active": None},
        {"is_active": False, "role": "ADMIN"},
        {"is_active": False, "extra": "nope"},
    ]
    for payload in bad_payloads:
        response = client.patch(
            f"{USERS_URL}/{staff_user.id}/status",
            json=payload,
            headers=admin_headers,
        )
        assert response.status_code == 422, payload

    missing = client.patch(
        f"{USERS_URL}/999999/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "User not found."


def test_admin_cannot_deactivate_self(
    client: TestClient, admin_user: User, admin_headers: dict, db_session: Session
) -> None:
    response = client.patch(
        f"{USERS_URL}/{admin_user.id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "You cannot deactivate your own account."

    db_session.expire_all()
    stored = db_session.get(User, admin_user.id)
    assert stored is not None
    assert stored.is_active is True
    assert client.get(ME_URL, headers=admin_headers).status_code == 200


# --- Role ---


def test_admin_can_change_user_role(
    client: TestClient, admin_headers: dict
) -> None:
    created = create_user(client, admin_headers, "promote@example.com", "Promote Me")
    user_id = created["id"]

    staff_login = client.post(
        LOGIN_URL, json={"email": "promote@example.com", "password": PASSWORD}
    )
    assert staff_login.status_code == 200
    staff_headers_for_user = {
        "Authorization": f"Bearer {staff_login.json()['access_token']}"
    }

    promoted = client.patch(
        f"{USERS_URL}/{user_id}/role",
        json={"role": "ADMIN"},
        headers=admin_headers,
    )
    assert promoted.status_code == 200
    assert_safe_user(promoted.json())
    assert promoted.json()["role"] == "ADMIN"

    # The old STAFF token is rejected at once because its role claim is stale.
    assert client.get(ME_URL, headers=staff_headers_for_user).status_code == 401

    admin_login = client.post(
        LOGIN_URL, json={"email": "promote@example.com", "password": PASSWORD}
    )
    assert admin_login.status_code == 200
    assert (
        client.get(
            ME_URL,
            headers={"Authorization": f"Bearer {admin_login.json()['access_token']}"},
        ).status_code
        == 200
    )

    demoted = client.patch(
        f"{USERS_URL}/{user_id}/role",
        json={"role": "STAFF"},
        headers=admin_headers,
    )
    assert demoted.status_code == 200
    assert demoted.json()["role"] == "STAFF"


def test_role_update_validation_and_missing_user(
    client: TestClient, admin_headers: dict, staff_user: User
) -> None:
    bad_payloads = [
        {},
        {"role": "SUPERUSER"},
        {"role": "admin"},
        {"role": "staff"},
        {"role": ""},
        {"role": None},
        {"role": "ADMIN", "is_active": False},
        {"role": "ADMIN", "extra": "nope"},
    ]
    for payload in bad_payloads:
        response = client.patch(
            f"{USERS_URL}/{staff_user.id}/role",
            json=payload,
            headers=admin_headers,
        )
        assert response.status_code == 422, payload

    missing = client.patch(
        f"{USERS_URL}/999999/role",
        json={"role": "ADMIN"},
        headers=admin_headers,
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "User not found."


def test_admin_cannot_demote_self(
    client: TestClient, admin_user: User, admin_headers: dict, db_session: Session
) -> None:
    response = client.patch(
        f"{USERS_URL}/{admin_user.id}/role",
        json={"role": "STAFF"},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "You cannot change your own role."

    same_role = client.patch(
        f"{USERS_URL}/{admin_user.id}/role",
        json={"role": "ADMIN"},
        headers=admin_headers,
    )
    assert same_role.status_code == 200
    assert same_role.json()["role"] == "ADMIN"

    db_session.expire_all()
    stored = db_session.get(User, admin_user.id)
    assert stored is not None
    assert stored.role == UserRole.ADMIN


def test_second_admin_can_be_demoted_when_another_admin_remains(
    client: TestClient, admin_headers: dict
) -> None:
    created = create_user(client, admin_headers, "second.admin@example.com", "Second Admin")
    user_id = created["id"]

    promoted = client.patch(
        f"{USERS_URL}/{user_id}/role",
        json={"role": "ADMIN"},
        headers=admin_headers,
    )
    assert promoted.status_code == 200

    # Two active admins exist, so one can be deactivated and then demoted.
    deactivated = client.patch(
        f"{USERS_URL}/{user_id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert deactivated.status_code == 200

    demoted = client.patch(
        f"{USERS_URL}/{user_id}/role",
        json={"role": "STAFF"},
        headers=admin_headers,
    )
    assert demoted.status_code == 200
    assert demoted.json()["role"] == "STAFF"


def test_last_active_admin_guard_in_service(
    db_session: Session, admin_user: User
) -> None:
    # admin_user is the only active ADMIN. Use a different admin as the caller
    # to reach the last-admin guard rather than the self-protection check.
    ghost_admin = User(
        id=999999,
        full_name="Ghost Admin",
        email="ghost.admin@example.com",
        hashed_password="not-used",
        role=UserRole.ADMIN,
        is_active=True,
    )

    with pytest.raises(HTTPException) as status_error:
        user_service.update_user_status(
            db_session,
            admin_user.id,
            UserStatusUpdate(is_active=False),
            current_admin=ghost_admin,
        )
    assert status_error.value.status_code == 409
    assert status_error.value.detail == "At least one active administrator is required."

    with pytest.raises(HTTPException) as role_error:
        user_service.update_user_role(
            db_session,
            admin_user.id,
            UserRoleUpdate(role=UserRole.STAFF),
            current_admin=ghost_admin,
        )
    assert role_error.value.status_code == 409
    assert role_error.value.detail == "At least one active administrator is required."

    db_session.expire_all()
    stored = db_session.get(User, admin_user.id)
    assert stored is not None
    assert stored.is_active is True
    assert stored.role == UserRole.ADMIN


# --- Initial admin CLI ---


def test_cli_create_initial_admin_sets_admin_and_hashes_password(
    db_session: Session,
) -> None:
    user = cli.create_initial_admin(
        db_session,
        full_name="  Root   Admin  ",
        email=" Root@Example.com ",
        password=PASSWORD,
    )

    assert user.full_name == "Root Admin"
    assert user.email == "root@example.com"
    assert user.role == UserRole.ADMIN
    assert user.is_active is True
    assert user.hashed_password != PASSWORD
    assert user.hashed_password.startswith("$argon2")


def test_cli_create_initial_admin_leaves_existing_users_unchanged(
    db_session: Session, staff_user: User
) -> None:
    before = (
        staff_user.email,
        staff_user.full_name,
        staff_user.role,
        staff_user.is_active,
        staff_user.hashed_password,
    )

    created = cli.create_initial_admin(
        db_session,
        full_name="Root Admin",
        email="root@example.com",
        password=PASSWORD,
    )

    db_session.refresh(staff_user)
    assert created.id != staff_user.id
    assert created.role == UserRole.ADMIN
    assert (
        staff_user.email,
        staff_user.full_name,
        staff_user.role,
        staff_user.is_active,
        staff_user.hashed_password,
    ) == before


def test_cli_create_initial_admin_rejects_duplicate_email(
    db_session: Session, admin_user: User
) -> None:
    original_hash = admin_user.hashed_password

    with pytest.raises(ValueError, match="already exists"):
        cli.create_initial_admin(
            db_session,
            full_name="Other Admin",
            email="ADMIN@example.com",
            password=PASSWORD,
        )

    count = db_session.scalar(select(func.count()).select_from(User))
    assert count == 1
    db_session.refresh(admin_user)
    assert admin_user.hashed_password == original_hash


def test_cli_validation_error_does_not_echo_password(db_session: Session) -> None:
    secret = "weakpassword"
    with pytest.raises(ValueError) as error:
        cli.create_initial_admin(
            db_session,
            full_name="Root Admin",
            email="root@example.com",
            password=secret,
        )

    assert secret not in str(error.value)
    count = db_session.scalar(select(func.count()).select_from(User))
    assert count == 0


def test_cli_main_prompts_for_password_without_printing_it(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: dict = {}

    class FakeSession:
        def close(self) -> None:
            calls["closed"] = True

    def fake_create_initial_admin(db, *, full_name, email, password):
        calls.update(full_name=full_name, email=email, password=password)
        return SimpleNamespace(email="root@example.com", id=7)

    passwords = iter([PASSWORD, PASSWORD])
    monkeypatch.setattr(cli, "SessionLocal", lambda: FakeSession())
    monkeypatch.setattr(cli, "create_initial_admin", fake_create_initial_admin)
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: next(passwords))

    exit_code = cli.main(
        [
            "create-admin",
            "--full-name",
            "Root Admin",
            "--email",
            " Root@Example.com ",
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert calls == {
        "full_name": "Root Admin",
        "email": "Root@Example.com",
        "password": PASSWORD,
        "closed": True,
    }
    assert PASSWORD not in captured.out
    assert PASSWORD not in captured.err
    assert "root@example.com" in captured.out


def test_cli_main_rejects_password_mismatch_without_echo(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail_session_local():
        raise AssertionError("No database session should be opened.")

    passwords = iter([PASSWORD, "Different123"])
    monkeypatch.setattr(cli, "SessionLocal", fail_session_local)
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: next(passwords))

    exit_code = cli.main(
        ["create-admin", "--full-name", "Root Admin", "--email", "root@example.com"]
    )
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "Passwords do not match." in captured.err
    assert PASSWORD not in captured.out
    assert PASSWORD not in captured.err
    assert "Different123" not in captured.out
    assert "Different123" not in captured.err


def test_cli_create_initial_admin_unaffected_in_production(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("CORS_ORIGINS", "https://stockwise.example.com")
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "false")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    get_settings.cache_clear()

    user = cli.create_initial_admin(
        db_session,
        full_name="Root Admin",
        email="root.prod@example.com",
        password=PASSWORD,
    )

    assert user.role == UserRole.ADMIN
    assert user.email == "root.prod@example.com"
