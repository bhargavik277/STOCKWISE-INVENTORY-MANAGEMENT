import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.supplier import Supplier
from app.services import supplier_service

SUPPLIERS_URL = "/api/v1/suppliers"
PRODUCTS_URL = "/api/v1/products"


def supplier_payload(name: str = "Acme Supply", **extra) -> dict:
    return {
        "name": name,
        "contact_person": "Jane Doe",
        "email": "Sales@Acme.example",
        "phone": "+1 (555) 123-4567",
        "address": "1 Main Street",
        **extra,
    }


def product_payload(sku: str, supplier_id: int) -> dict:
    return {
        "name": "Linked Product",
        "sku": sku,
        "unit_price": "10.00",
        "reorder_level": 2,
        "supplier_id": supplier_id,
    }


# --- Create ---


def test_admin_can_create_supplier(client: TestClient, admin_headers: dict) -> None:
    response = client.post(
        SUPPLIERS_URL,
        json={
            "name": "  Acme   Supply  ",
            "contact_person": "  Jane Doe ",
            "email": " Sales@Acme.example ",
            "phone": " +1 (555) 123-4567 ",
            "address": "  1 Main Street  ",
        },
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == "Acme Supply"
    assert body["contact_person"] == "Jane Doe"
    assert body["email"] == "sales@acme.example"
    assert body["phone"] == "+1 (555) 123-4567"
    assert body["address"] == "1 Main Street"
    assert "created_at" in body
    assert "products" not in body


def test_create_supplier_optional_fields_become_null(
    client: TestClient, admin_headers: dict
) -> None:
    response = client.post(
        SUPPLIERS_URL,
        json={
            "name": "Minimal Supplier",
            "contact_person": "   ",
            "email": None,
            "phone": "   ",
            "address": "   ",
        },
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["contact_person"] is None
    assert body["email"] is None
    assert body["phone"] is None
    assert body["address"] is None


def test_create_supplier_validates_input(
    client: TestClient, admin_headers: dict
) -> None:
    bad_payloads = [
        supplier_payload("   "),
        supplier_payload("x" * 151),
        supplier_payload(contact_person="x" * 151),
        supplier_payload(email="not-an-email"),
        supplier_payload(phone="call me"),
        supplier_payload(phone="+"),
        supplier_payload(phone="1" * 51),
        supplier_payload(address="x" * 2001),
        supplier_payload(extra_field="nope"),
    ]
    for payload in bad_payloads:
        response = client.post(SUPPLIERS_URL, json=payload, headers=admin_headers)
        assert response.status_code == 422, payload


def test_create_supplier_requires_admin(client: TestClient, staff_headers: dict) -> None:
    no_token = client.post(SUPPLIERS_URL, json=supplier_payload())
    assert no_token.status_code == 401

    staff = client.post(SUPPLIERS_URL, json=supplier_payload(), headers=staff_headers)
    assert staff.status_code == 403
    assert staff.json()["detail"] == "Admin access is required."


def test_create_supplier_rejects_duplicate_name(
    client: TestClient, admin_headers: dict
) -> None:
    first = client.post(
        SUPPLIERS_URL, json=supplier_payload("Tools Ltd"), headers=admin_headers
    )
    assert first.status_code == 201

    exact = client.post(
        SUPPLIERS_URL, json=supplier_payload("Tools Ltd"), headers=admin_headers
    )
    assert exact.status_code == 409
    assert exact.json()["detail"] == "A supplier with this name already exists."

    different_case = client.post(
        SUPPLIERS_URL,
        json=supplier_payload("  tools   ltd "),
        headers=admin_headers,
    )
    assert different_case.status_code == 409


def test_database_blocks_duplicate_normalized_supplier_names(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    created = client.post(
        SUPPLIERS_URL, json=supplier_payload("Acme Supply"), headers=admin_headers
    )
    assert created.status_code == 201

    # Bypass the service and the API check to test the database index itself.
    for duplicate_name in ("acme supply", "  ACME SUPPLY  "):
        db_session.add(Supplier(name=duplicate_name))
        with pytest.raises(IntegrityError):
            db_session.commit()
        db_session.rollback()

    count = (
        db_session.scalar(
            select(func.count())
            .select_from(Supplier)
            .where(func.lower(func.btrim(Supplier.name)) == "acme supply")
        )
        or 0
    )
    assert count == 1


def test_create_supplier_returns_409_when_database_catches_race(
    client: TestClient,
    admin_headers: dict,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = client.post(
        SUPPLIERS_URL, json=supplier_payload("Race Supply"), headers=admin_headers
    )
    assert first.status_code == 201

    # Simulate two requests that both pass the service pre-check.
    monkeypatch.setattr(
        supplier_service, "_ensure_name_available", lambda *args, **kwargs: None
    )

    response = client.post(
        SUPPLIERS_URL, json=supplier_payload("race supply"), headers=admin_headers
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "A supplier with this name already exists."

    count = (
        db_session.scalar(
            select(func.count())
            .select_from(Supplier)
            .where(func.lower(func.btrim(Supplier.name)) == "race supply")
        )
        or 0
    )
    assert count == 1


def test_update_supplier_returns_409_when_database_catches_race(
    client: TestClient,
    admin_headers: dict,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = client.post(
        SUPPLIERS_URL, json=supplier_payload("First Race"), headers=admin_headers
    )
    second = client.post(
        SUPPLIERS_URL, json=supplier_payload("Second Race"), headers=admin_headers
    )
    assert first.status_code == second.status_code == 201
    second_id = second.json()["id"]

    monkeypatch.setattr(
        supplier_service, "_ensure_name_available", lambda *args, **kwargs: None
    )

    response = client.put(
        f"{SUPPLIERS_URL}/{second_id}",
        json=supplier_payload("  first race "),
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "A supplier with this name already exists."

    db_session.expire_all()
    stored = db_session.get(Supplier, second_id)
    assert stored is not None
    assert stored.name == "Second Race"


# --- List ---


def test_list_suppliers_requires_login_and_allows_staff(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    assert client.get(SUPPLIERS_URL).status_code == 401

    for name in ("Zeta Supply", "Alpha Supply"):
        created = client.post(
            SUPPLIERS_URL, json={"name": name}, headers=admin_headers
        )
        assert created.status_code == 201

    response = client.get(SUPPLIERS_URL, headers=staff_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["pages"] == 1
    assert [item["name"] for item in body["items"]] == ["Alpha Supply", "Zeta Supply"]


def test_list_suppliers_pagination_search_and_wildcards(
    client: TestClient, admin_headers: dict
) -> None:
    for name in ("Alpha Supply", "Beta Supply", "Gamma Supply", "100% Parts"):
        assert (
            client.post(
                SUPPLIERS_URL, json={"name": name}, headers=admin_headers
            ).status_code
            == 201
        )

    page1 = client.get(
        f"{SUPPLIERS_URL}?page=1&page_size=2", headers=admin_headers
    ).json()
    assert page1["total"] == 4
    assert page1["pages"] == 2
    assert [item["name"] for item in page1["items"]] == ["100% Parts", "Alpha Supply"]

    page2 = client.get(
        f"{SUPPLIERS_URL}?page=2&page_size=2", headers=admin_headers
    ).json()
    assert page2["page"] == 2
    assert [item["name"] for item in page2["items"]] == ["Beta Supply", "Gamma Supply"]

    searched = client.get(f"{SUPPLIERS_URL}?search=beta", headers=admin_headers).json()
    assert searched["total"] == 1
    assert [item["name"] for item in searched["items"]] == ["Beta Supply"]

    wildcard = client.get(f"{SUPPLIERS_URL}?search=100%25", headers=admin_headers).json()
    assert [item["name"] for item in wildcard["items"]] == ["100% Parts"]

    none_found = client.get(
        f"{SUPPLIERS_URL}?search=missing", headers=admin_headers
    ).json()
    assert none_found["total"] == 0
    assert none_found["items"] == []


def test_list_suppliers_rejects_bad_pagination(
    client: TestClient, admin_headers: dict
) -> None:
    assert client.get(f"{SUPPLIERS_URL}?page=0", headers=admin_headers).status_code == 422
    assert (
        client.get(f"{SUPPLIERS_URL}?page_size=0", headers=admin_headers).status_code
        == 422
    )
    assert (
        client.get(f"{SUPPLIERS_URL}?page_size=101", headers=admin_headers).status_code
        == 422
    )


# --- Read one ---


def test_get_supplier_detail_and_missing(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    created = client.post(
        SUPPLIERS_URL, json=supplier_payload("Readable Supply"), headers=admin_headers
    )
    supplier_id = created.json()["id"]

    assert client.get(f"{SUPPLIERS_URL}/{supplier_id}").status_code == 401

    response = client.get(f"{SUPPLIERS_URL}/{supplier_id}", headers=staff_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Readable Supply"
    assert response.json()["email"] == "sales@acme.example"

    missing = client.get(f"{SUPPLIERS_URL}/999999", headers=staff_headers)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Supplier not found."


# --- Update ---


def test_admin_can_update_supplier(client: TestClient, admin_headers: dict) -> None:
    created = client.post(
        SUPPLIERS_URL, json=supplier_payload("Old Supplier"), headers=admin_headers
    )
    supplier_id = created.json()["id"]

    response = client.put(
        f"{SUPPLIERS_URL}/{supplier_id}",
        json={
            "name": "New Supplier",
            "contact_person": "John Smith",
            "email": "NEW@Example.com",
            "phone": "555-0100",
            "address": "2 Side Street",
        },
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == supplier_id
    assert body["name"] == "New Supplier"
    assert body["contact_person"] == "John Smith"
    assert body["email"] == "new@example.com"
    assert body["phone"] == "555-0100"
    assert body["address"] == "2 Side Street"


def test_update_supplier_keeps_own_name_and_clears_optional_fields(
    client: TestClient, admin_headers: dict
) -> None:
    created = client.post(
        SUPPLIERS_URL, json=supplier_payload("Same Supplier"), headers=admin_headers
    )
    supplier_id = created.json()["id"]

    response = client.put(
        f"{SUPPLIERS_URL}/{supplier_id}",
        json={
            "name": "same supplier",
            "contact_person": None,
            "email": None,
            "phone": None,
            "address": None,
        },
        headers=admin_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "same supplier"
    assert body["contact_person"] is None
    assert body["email"] is None
    assert body["phone"] is None
    assert body["address"] is None


def test_update_supplier_rejects_duplicate_name(
    client: TestClient, admin_headers: dict
) -> None:
    client.post(SUPPLIERS_URL, json={"name": "First Supplier"}, headers=admin_headers)
    second = client.post(
        SUPPLIERS_URL, json={"name": "Second Supplier"}, headers=admin_headers
    )

    response = client.put(
        f"{SUPPLIERS_URL}/{second.json()['id']}",
        json={"name": " first supplier "},
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "A supplier with this name already exists."


def test_update_supplier_errors(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    created = client.post(
        SUPPLIERS_URL, json=supplier_payload("Editable"), headers=admin_headers
    )
    supplier_id = created.json()["id"]
    payload = supplier_payload("Changed")

    assert client.put(f"{SUPPLIERS_URL}/{supplier_id}", json=payload).status_code == 401
    assert (
        client.put(
            f"{SUPPLIERS_URL}/{supplier_id}", json=payload, headers=staff_headers
        ).status_code
        == 403
    )
    missing = client.put(
        f"{SUPPLIERS_URL}/999999", json=payload, headers=admin_headers
    )
    assert missing.status_code == 404

    invalid_values = [
        {"name": "   "},
        {"name": "Bad Email", "email": "bad"},
        {"name": "Bad Phone", "phone": "abc"},
        {"name": "Extra Field", "extra_field": "nope"},
        {},
    ]
    for invalid in invalid_values:
        response = client.put(
            f"{SUPPLIERS_URL}/{supplier_id}", json=invalid, headers=admin_headers
        )
        assert response.status_code == 422, invalid


# --- Delete ---


def test_admin_can_delete_supplier(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    created = client.post(
        SUPPLIERS_URL, json=supplier_payload("Temporary"), headers=admin_headers
    )
    supplier_id = created.json()["id"]

    response = client.delete(f"{SUPPLIERS_URL}/{supplier_id}", headers=admin_headers)
    assert response.status_code == 204

    assert (
        client.get(f"{SUPPLIERS_URL}/{supplier_id}", headers=admin_headers).status_code
        == 404
    )
    assert db_session.get(Supplier, supplier_id) is None


def test_delete_supplier_keeps_products_and_clears_supplier_link(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    supplier = client.post(
        SUPPLIERS_URL, json=supplier_payload("Linked Supplier"), headers=admin_headers
    )
    supplier_id = supplier.json()["id"]
    product = client.post(
        PRODUCTS_URL,
        json=product_payload("SUP-LINK-1", supplier_id),
        headers=admin_headers,
    )
    assert product.status_code == 201
    product_id = product.json()["id"]

    deleted = client.delete(f"{SUPPLIERS_URL}/{supplier_id}", headers=admin_headers)
    assert deleted.status_code == 204

    fetched = client.get(f"{PRODUCTS_URL}/{product_id}", headers=admin_headers)
    assert fetched.status_code == 200
    assert fetched.json()["supplier_id"] is None

    stored = db_session.scalar(select(Product).where(Product.id == product_id))
    assert stored is not None
    assert stored.supplier_id is None


def test_delete_supplier_errors(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    created = client.post(
        SUPPLIERS_URL, json=supplier_payload("Protected"), headers=admin_headers
    )
    supplier_id = created.json()["id"]

    assert client.delete(f"{SUPPLIERS_URL}/{supplier_id}").status_code == 401
    assert (
        client.delete(
            f"{SUPPLIERS_URL}/{supplier_id}", headers=staff_headers
        ).status_code
        == 403
    )
    missing = client.delete(f"{SUPPLIERS_URL}/999999", headers=admin_headers)
    assert missing.status_code == 404

    still_there = client.get(f"{SUPPLIERS_URL}/{supplier_id}", headers=admin_headers)
    assert still_there.status_code == 200
