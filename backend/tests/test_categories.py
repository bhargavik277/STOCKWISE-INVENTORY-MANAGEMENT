import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.services import category_service

CATEGORIES_URL = "/api/v1/categories"
PRODUCTS_URL = "/api/v1/products"


def category_payload(name: str = "Electronics", **extra) -> dict:
    return {"name": name, "description": "Devices and parts", **extra}


def product_payload(sku: str = "SKU-001", **extra) -> dict:
    return {
        "name": "Test Product",
        "sku": sku,
        "unit_price": "10.00",
        "reorder_level": 2,
        **extra,
    }


# --- Create ---


def test_admin_can_create_category(client: TestClient, admin_headers: dict) -> None:
    response = client.post(
        CATEGORIES_URL, json=category_payload(), headers=admin_headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == "Electronics"
    assert body["description"] == "Devices and parts"
    assert "created_at" in body


def test_create_category_trims_name_and_turns_blank_description_into_null(
    client: TestClient, admin_headers: dict
) -> None:
    response = client.post(
        CATEGORIES_URL,
        json={"name": "  Home   Office ", "description": "   "},
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Home Office"
    assert body["description"] is None


def test_create_category_requires_admin(client: TestClient, staff_headers: dict) -> None:
    no_token = client.post(CATEGORIES_URL, json=category_payload())
    assert no_token.status_code == 401

    staff = client.post(
        CATEGORIES_URL, json=category_payload(), headers=staff_headers
    )
    assert staff.status_code == 403
    assert staff.json()["detail"] == "Admin access is required."


def test_create_category_rejects_duplicate_name(
    client: TestClient, admin_headers: dict
) -> None:
    first = client.post(
        CATEGORIES_URL, json=category_payload("Tools"), headers=admin_headers
    )
    assert first.status_code == 201

    exact = client.post(
        CATEGORIES_URL, json=category_payload("Tools"), headers=admin_headers
    )
    assert exact.status_code == 409
    assert exact.json()["detail"] == "A category with this name already exists."

    different_case = client.post(
        CATEGORIES_URL, json=category_payload("  tools "), headers=admin_headers
    )
    assert different_case.status_code == 409


def test_create_category_rejects_whitespace_duplicate_name(
    client: TestClient, admin_headers: dict
) -> None:
    first = client.post(
        CATEGORIES_URL, json=category_payload("Office Supplies"), headers=admin_headers
    )
    assert first.status_code == 201

    padded = client.post(
        CATEGORIES_URL,
        json=category_payload("   Office   Supplies   "),
        headers=admin_headers,
    )
    assert padded.status_code == 409
    assert padded.json()["detail"] == "A category with this name already exists."


def test_database_blocks_duplicate_normalized_category_names(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    created = client.post(
        CATEGORIES_URL, json=category_payload("Hardware"), headers=admin_headers
    )
    assert created.status_code == 201

    # Bypass the service and the API check to test the database index itself.
    for duplicate_name in ("Hardware", "hardware", "  HARDWARE  "):
        db_session.add(Category(name=duplicate_name))
        with pytest.raises(IntegrityError):
            db_session.commit()
        db_session.rollback()

    count = (
        db_session.scalar(
            select(func.count())
            .select_from(Category)
            .where(func.lower(func.btrim(Category.name)) == "hardware")
        )
        or 0
    )
    assert count == 1


def test_create_category_returns_409_when_database_catches_race(
    client: TestClient,
    admin_headers: dict,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = client.post(
        CATEGORIES_URL, json=category_payload("Race Category"), headers=admin_headers
    )
    assert first.status_code == 201

    # Simulate two requests that both pass the service pre-check.
    monkeypatch.setattr(
        category_service, "_ensure_name_available", lambda *args, **kwargs: None
    )

    response = client.post(
        CATEGORIES_URL, json=category_payload("race category"), headers=admin_headers
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "A category with this name already exists."

    count = (
        db_session.scalar(
            select(func.count())
            .select_from(Category)
            .where(func.lower(func.btrim(Category.name)) == "race category")
        )
        or 0
    )
    assert count == 1


def test_update_category_returns_409_when_database_catches_race(
    client: TestClient,
    admin_headers: dict,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = client.post(
        CATEGORIES_URL, json=category_payload("First Race"), headers=admin_headers
    )
    second = client.post(
        CATEGORIES_URL, json=category_payload("Second Race"), headers=admin_headers
    )
    assert first.status_code == second.status_code == 201
    second_id = second.json()["id"]

    monkeypatch.setattr(
        category_service, "_ensure_name_available", lambda *args, **kwargs: None
    )

    response = client.put(
        f"{CATEGORIES_URL}/{second_id}",
        json=category_payload("  first race "),
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "A category with this name already exists."

    db_session.expire_all()
    stored = db_session.get(Category, second_id)
    assert stored is not None
    assert stored.name == "Second Race"


def test_create_category_validates_input(
    client: TestClient, admin_headers: dict
) -> None:
    empty = client.post(
        CATEGORIES_URL, json={"name": "   "}, headers=admin_headers
    )
    assert empty.status_code == 422

    too_long = client.post(
        CATEGORIES_URL, json={"name": "x" * 101}, headers=admin_headers
    )
    assert too_long.status_code == 422

    extra_field = client.post(
        CATEGORIES_URL, json=category_payload(id=50), headers=admin_headers
    )
    assert extra_field.status_code == 422


# --- List and read ---


def test_list_categories_requires_login_and_allows_staff(
    client: TestClient, staff_headers: dict, admin_headers: dict
) -> None:
    assert client.get(CATEGORIES_URL).status_code == 401

    for name in ("Zeta", "Alpha", "Middle"):
        created = client.post(
            CATEGORIES_URL, json={"name": name}, headers=admin_headers
        )
        assert created.status_code == 201

    response = client.get(CATEGORIES_URL, headers=staff_headers)
    assert response.status_code == 200
    names = [item["name"] for item in response.json()]
    assert names == ["Alpha", "Middle", "Zeta"]


def test_get_category_detail_and_missing(
    client: TestClient, staff_headers: dict, admin_headers: dict
) -> None:
    created = client.post(
        CATEGORIES_URL, json=category_payload("Books"), headers=admin_headers
    )
    category_id = created.json()["id"]

    assert client.get(f"{CATEGORIES_URL}/{category_id}").status_code == 401

    response = client.get(f"{CATEGORIES_URL}/{category_id}", headers=staff_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Books"

    missing = client.get(f"{CATEGORIES_URL}/999999", headers=staff_headers)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Category not found."


# --- Update ---


def test_admin_can_update_category(
    client: TestClient, admin_headers: dict
) -> None:
    created = client.post(
        CATEGORIES_URL, json=category_payload("Old Name"), headers=admin_headers
    )
    category_id = created.json()["id"]

    response = client.put(
        f"{CATEGORIES_URL}/{category_id}",
        json={"name": "New Name", "description": "Updated"},
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == category_id
    assert body["name"] == "New Name"
    assert body["description"] == "Updated"


def test_update_category_keeps_own_name(client: TestClient, admin_headers: dict) -> None:
    created = client.post(
        CATEGORIES_URL, json=category_payload("Same Name"), headers=admin_headers
    )
    category_id = created.json()["id"]

    response = client.put(
        f"{CATEGORIES_URL}/{category_id}",
        json={"name": "Same Name", "description": "Changed"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["description"] == "Changed"


def test_update_category_rejects_duplicate_name(
    client: TestClient, admin_headers: dict
) -> None:
    first = client.post(
        CATEGORIES_URL, json={"name": "First"}, headers=admin_headers
    )
    second = client.post(
        CATEGORIES_URL, json={"name": "Second"}, headers=admin_headers
    )
    assert first.status_code == second.status_code == 201

    for duplicate_name in ("First", "first", "  FIRST  "):
        response = client.put(
            f"{CATEGORIES_URL}/{second.json()['id']}",
            json={"name": duplicate_name},
            headers=admin_headers,
        )
        assert response.status_code == 409
        assert response.json()["detail"] == "A category with this name already exists."


def test_update_category_errors(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    created = client.post(
        CATEGORIES_URL, json={"name": "Editable"}, headers=admin_headers
    )
    category_id = created.json()["id"]
    payload = {"name": "Changed"}

    assert (
        client.put(f"{CATEGORIES_URL}/{category_id}", json=payload).status_code
        == 401
    )
    assert (
        client.put(
            f"{CATEGORIES_URL}/{category_id}", json=payload, headers=staff_headers
        ).status_code
        == 403
    )
    missing = client.put(
        f"{CATEGORIES_URL}/999999", json=payload, headers=admin_headers
    )
    assert missing.status_code == 404


# --- Delete ---


def test_admin_can_delete_category(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    created = client.post(
        CATEGORIES_URL, json={"name": "Temporary"}, headers=admin_headers
    )
    category_id = created.json()["id"]

    response = client.delete(f"{CATEGORIES_URL}/{category_id}", headers=admin_headers)
    assert response.status_code == 204

    assert (
        client.get(f"{CATEGORIES_URL}/{category_id}", headers=admin_headers).status_code
        == 404
    )
    assert db_session.get(Category, category_id) is None


def test_delete_category_keeps_products_and_clears_category_link(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    category = client.post(
        CATEGORIES_URL, json={"name": "Linked"}, headers=admin_headers
    )
    category_id = category.json()["id"]
    product = client.post(
        PRODUCTS_URL,
        json=product_payload("LINK-1", category_id=category_id),
        headers=admin_headers,
    )
    assert product.status_code == 201
    product_id = product.json()["id"]

    deleted = client.delete(f"{CATEGORIES_URL}/{category_id}", headers=admin_headers)
    assert deleted.status_code == 204

    # The product still exists and its category link is empty.
    fetched = client.get(f"{PRODUCTS_URL}/{product_id}", headers=admin_headers)
    assert fetched.status_code == 200
    assert fetched.json()["category_id"] is None

    from app.models.product import Product

    stored = db_session.scalar(select(Product).where(Product.id == product_id))
    assert stored is not None
    assert stored.category_id is None


def test_delete_category_errors(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    created = client.post(
        CATEGORIES_URL, json={"name": "Protected"}, headers=admin_headers
    )
    category_id = created.json()["id"]

    assert client.delete(f"{CATEGORIES_URL}/{category_id}").status_code == 401
    assert (
        client.delete(f"{CATEGORIES_URL}/{category_id}", headers=staff_headers).status_code
        == 403
    )
    missing = client.delete(f"{CATEGORIES_URL}/999999", headers=admin_headers)
    assert missing.status_code == 404

    # Failed attempts did not delete the category.
    still_there = client.get(f"{CATEGORIES_URL}/{category_id}", headers=admin_headers)
    assert still_there.status_code == 200
