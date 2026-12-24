import importlib.util
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.stock_movement import MovementType, StockMovement
from app.models.supplier import Supplier
from app.models.user import User

CATEGORIES_URL = "/api/v1/categories"
PRODUCTS_URL = "/api/v1/products"


def product_payload(sku: str = "SKU-001", **extra) -> dict:
    return {
        "name": "Test Product",
        "sku": sku,
        "description": "A test product",
        "unit_price": "19.99",
        "reorder_level": 5,
        **extra,
    }


def make_category(client: TestClient, headers: dict, name: str = "Electronics") -> int:
    response = client.post(CATEGORIES_URL, json={"name": name}, headers=headers)
    assert response.status_code == 201
    return response.json()["id"]


def make_supplier(db_session: Session, name: str = "Acme Supply") -> Supplier:
    supplier = Supplier(name=name, email="supply@example.com")
    db_session.add(supplier)
    db_session.commit()
    db_session.refresh(supplier)
    return supplier


def make_product(
    client: TestClient, headers: dict, sku: str = "SKU-001", **extra
) -> dict:
    response = client.post(
        PRODUCTS_URL, json=product_payload(sku, **extra), headers=headers
    )
    assert response.status_code == 201
    return response.json()


def as_decimal(value: object) -> Decimal:
    return Decimal(str(value))


# --- Create ---


def test_admin_can_create_product(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    category_id = make_category(client, admin_headers)
    supplier = make_supplier(db_session)

    response = client.post(
        PRODUCTS_URL,
        json=product_payload(
            "  ab-100 ", category_id=category_id, supplier_id=supplier.id
        ),
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == "Test Product"
    assert body["sku"] == "AB-100"
    assert body["description"] == "A test product"
    assert body["category_id"] == category_id
    assert body["supplier_id"] == supplier.id
    assert as_decimal(body["unit_price"]) == Decimal("19.99")
    assert body["quantity_on_hand"] == 0
    assert body["reorder_level"] == 5
    assert "created_at" in body and "updated_at" in body
    assert "movements" not in body
    assert "category" not in body and "supplier" not in body


def test_create_product_defaults_to_zero_price_level_and_quantity(
    client: TestClient, admin_headers: dict
) -> None:
    response = client.post(
        PRODUCTS_URL,
        json={"name": "Bare Product", "sku": "BARE-1"},
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert as_decimal(body["unit_price"]) == Decimal("0.00")
    assert body["reorder_level"] == 0
    assert body["quantity_on_hand"] == 0
    assert body["description"] is None
    assert body["category_id"] is None
    assert body["supplier_id"] is None


def test_create_product_ignores_quantity_on_hand(  # noqa: E501
    client: TestClient, admin_headers: dict
) -> None:
    response = client.post(
        PRODUCTS_URL,
        json=product_payload(quantity_on_hand=50),
        headers=admin_headers,
    )
    assert response.status_code == 422

    created = client.post(
        PRODUCTS_URL, json=product_payload("NORMAL-1"), headers=admin_headers
    )
    assert created.status_code == 201
    assert created.json()["quantity_on_hand"] == 0


def test_create_product_requires_admin(client: TestClient, staff_headers: dict) -> None:
    no_token = client.post(PRODUCTS_URL, json=product_payload())
    assert no_token.status_code == 401

    staff = client.post(
        PRODUCTS_URL, json=product_payload(), headers=staff_headers
    )
    assert staff.status_code == 403
    assert staff.json()["detail"] == "Admin access is required."


def test_create_product_rejects_duplicate_sku(
    client: TestClient, admin_headers: dict
) -> None:
    first = client.post(
        PRODUCTS_URL, json=product_payload("DUP-1"), headers=admin_headers
    )
    assert first.status_code == 201

    exact = client.post(
        PRODUCTS_URL, json=product_payload("DUP-1"), headers=admin_headers
    )
    assert exact.status_code == 409
    assert exact.json()["detail"] == "A product with this SKU already exists."

    different_case = client.post(
        PRODUCTS_URL, json=product_payload(" dup-1 "), headers=admin_headers
    )
    assert different_case.status_code == 409


def test_database_blocks_duplicate_normalized_product_skus(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    created = client.post(
        PRODUCTS_URL, json=product_payload("SKU-DB-1"), headers=admin_headers
    )
    assert created.status_code == 201

    # Bypass API validation and service checks to test the DB unique index directly.
    for duplicate_sku in ("SKU-DB-1", "sku-db-1", "  sku-db-1  "):
        db_session.add(
            Product(
                name="Duplicate SKU Product",
                sku=duplicate_sku,
                unit_price=Decimal("1.00"),
                quantity_on_hand=0,
                reorder_level=0,
            )
        )
        with pytest.raises(IntegrityError) as exc_info:
            db_session.commit()
        diag = getattr(exc_info.value.orig, "diag", None)
        if diag is not None and diag.constraint_name is not None:
            assert diag.constraint_name == "uq_products_sku_normalized"
        db_session.rollback()

    count = (
        db_session.scalar(
            select(func.count())
            .select_from(Product)
            .where(func.lower(func.btrim(Product.sku)) == "sku-db-1")
        )
        or 0
    )
    assert count == 1


def test_service_rejects_duplicate_sku_when_existing_row_has_whitespace(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    # Simulate a legacy or direct-SQL row with surrounding whitespace and lowercase.
    db_session.add(
        Product(
            name="Legacy Product",
            sku="  raw-sku-1  ",
            unit_price=Decimal("10.00"),
            quantity_on_hand=0,
            reorder_level=0,
        )
    )
    db_session.commit()

    response = client.post(
        PRODUCTS_URL, json=product_payload("RAW-SKU-1"), headers=admin_headers
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "A product with this SKU already exists."


def test_create_product_does_not_mask_unrelated_integrity_error(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    def fail_with_other_constraint(session, flush_context, instances):
        if any(isinstance(obj, Product) for obj in session.new):
            raise IntegrityError(
                "INSERT INTO products",
                {},
                Exception('violates check constraint "ck_products_unit_price_non_negative"'),
            )

    event.listen(db_session, "before_flush", fail_with_other_constraint)
    try:
        with pytest.raises(IntegrityError, match="ck_products_unit_price_non_negative"):
            client.post(
                PRODUCTS_URL,
                json=product_payload("MASK-1"),
                headers=admin_headers,
            )
    finally:
        event.remove(db_session, "before_flush", fail_with_other_constraint)


def _load_sku_migration():
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "8b4d0f6e2a31_enforce_unique_normalized_product_skus.py"
    )
    spec = importlib.util.spec_from_file_location("sku_migration", migration_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_sku_uniqueness_preflight_blocks_collisions(
    db_session: Session,
) -> None:
    migration = _load_sku_migration()
    connection = db_session.connection()

    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()
        # Insert two rows that differ only by case and outer whitespace.
        connection.execute(
            text(
                "INSERT INTO products (name, sku, unit_price, quantity_on_hand, reorder_level) "
                "VALUES ('One', 'mig-dup', 1.00, 0, 0), ('Two', '  MIG-DUP  ', 1.00, 0, 0)"
            )
        )
        with pytest.raises(RuntimeError, match="mig-dup"):
            migration.upgrade()

    # Outer db_session fixture rolls back all rows and DDL cleanly.


def test_migration_sku_uniqueness_downgrade_and_upgrade_roundtrip(
    db_session: Session,
) -> None:
    migration = _load_sku_migration()
    connection = db_session.connection()

    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()
        constraints = set(
            connection.scalars(
                text(
                    "SELECT conname FROM pg_constraint "
                    "WHERE conrelid = 'products'::regclass AND contype = 'u'"
                )
            )
        )
        assert "uq_products_sku" in constraints

        indexes = set(
            connection.scalars(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'products'")
            )
        )
        assert "uq_products_sku_normalized" not in indexes
        assert "ix_products_sku" not in indexes

        migration.upgrade()
        constraints_after = set(
            connection.scalars(
                text(
                    "SELECT conname FROM pg_constraint "
                    "WHERE conrelid = 'products'::regclass AND contype = 'u'"
                )
            )
        )
        assert "uq_products_sku" not in constraints_after

        index_def = connection.scalar(
            text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE tablename = 'products' AND indexname = 'uq_products_sku_normalized'"
            )
        )
        assert index_def is not None
        assert "UNIQUE INDEX uq_products_sku_normalized" in index_def
        assert "lower(btrim((sku)::text))" in index_def

        indexes_after = set(
            connection.scalars(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'products'")
            )
        )
        assert "ix_products_sku" in indexes_after

    # Outer db_session fixture rolls back cleanly.


def test_create_product_rejects_invalid_values(
    client: TestClient, admin_headers: dict
) -> None:
    bad_payloads = [
        product_payload("BAD-1", name="   "),
        product_payload("BAD-2", name="x" * 151),
        product_payload(""),
        product_payload("x" * 65),
        product_payload("BAD-3", unit_price="-0.01"),
        product_payload("BAD-4", unit_price="abc"),
        product_payload("BAD-5", unit_price="12345678901.00"),  # more than 10 digits
        product_payload("BAD-6", unit_price="1.999"),  # more than 2 decimals
        product_payload("BAD-7", reorder_level=-1),
        product_payload("BAD-8", reorder_level=1.5),
        product_payload("BAD-9", description="x" * 2001),
        product_payload("BAD-10", category_id=0),
        product_payload("BAD-11", supplier_id=-3),
        product_payload("BAD-12", extra_field="nope"),
    ]
    for payload in bad_payloads:
        response = client.post(PRODUCTS_URL, json=payload, headers=admin_headers)
        assert response.status_code == 422, payload


def test_create_product_rejects_missing_category_or_supplier(
    client: TestClient, admin_headers: dict
) -> None:
    bad_category = client.post(
        PRODUCTS_URL,
        json=product_payload("NO-CAT", category_id=999999),
        headers=admin_headers,
    )
    assert bad_category.status_code == 422
    assert bad_category.json()["detail"] == "Category does not exist."

    bad_supplier = client.post(
        PRODUCTS_URL,
        json=product_payload("NO-SUP", supplier_id=999999),
        headers=admin_headers,
    )
    assert bad_supplier.status_code == 422
    assert bad_supplier.json()["detail"] == "Supplier does not exist."


# --- List, pagination, search, filter ---


def test_list_products_requires_login_and_allows_staff(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    assert client.get(PRODUCTS_URL).status_code == 401

    make_product(client, admin_headers, "A-1", name="Alpha")
    response = client.get(PRODUCTS_URL, headers=staff_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["pages"] == 1
    assert [item["sku"] for item in body["items"]] == ["A-1"]


def test_list_products_empty(client: TestClient, staff_headers: dict) -> None:
    response = client.get(PRODUCTS_URL, headers=staff_headers)
    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 20,
        "pages": 0,
    }


def test_list_products_pagination(
    client: TestClient, admin_headers: dict
) -> None:
    for index in range(5):
        make_product(client, admin_headers, f"P-{index}", name=f"Product {index}")

    page1 = client.get(
        f"{PRODUCTS_URL}?page=1&page_size=2", headers=admin_headers
    ).json()
    assert page1["total"] == 5
    assert page1["pages"] == 3
    assert page1["page"] == 1
    assert page1["page_size"] == 2
    assert [item["name"] for item in page1["items"]] == ["Product 0", "Product 1"]

    page3 = client.get(
        f"{PRODUCTS_URL}?page=3&page_size=2", headers=admin_headers
    ).json()
    assert page3["page"] == 3
    assert [item["name"] for item in page3["items"]] == ["Product 4"]

    beyond = client.get(
        f"{PRODUCTS_URL}?page=4&page_size=2", headers=admin_headers
    ).json()
    assert beyond["total"] == 5
    assert beyond["items"] == []

    huge_page = client.get(
        f"{PRODUCTS_URL}?page=100000000000000000000&page_size=2",
        headers=admin_headers,
    )
    assert huge_page.status_code == 200
    assert huge_page.json()["total"] == 5
    assert huge_page.json()["pages"] == 3
    assert huge_page.json()["items"] == []


def test_list_products_rejects_bad_pagination(
    client: TestClient, admin_headers: dict
) -> None:
    assert client.get(f"{PRODUCTS_URL}?page=0", headers=admin_headers).status_code == 422
    assert (
        client.get(f"{PRODUCTS_URL}?page_size=0", headers=admin_headers).status_code
        == 422
    )
    assert (
        client.get(f"{PRODUCTS_URL}?page_size=101", headers=admin_headers).status_code
        == 422
    )


def test_list_products_search_by_name_and_sku(
    client: TestClient, admin_headers: dict
) -> None:
    make_product(client, admin_headers, "EL-100", name="Wireless Mouse")
    make_product(client, admin_headers, "EL-200", name="USB Cable")
    make_product(client, admin_headers, "OF-300", name="Desk Lamp")

    by_name = client.get(
        f"{PRODUCTS_URL}?search=mouse", headers=admin_headers
    ).json()
    assert [item["sku"] for item in by_name["items"]] == ["EL-100"]

    by_sku = client.get(
        f"{PRODUCTS_URL}?search=of-3", headers=admin_headers
    ).json()
    assert [item["sku"] for item in by_sku["items"]] == ["OF-300"]

    none_found = client.get(
        f"{PRODUCTS_URL}?search=printer", headers=admin_headers
    ).json()
    assert none_found["total"] == 0
    assert none_found["items"] == []


def test_list_products_search_treats_wildcards_as_text(
    client: TestClient, admin_headers: dict
) -> None:
    make_product(client, admin_headers, "W-1", name="100% Cotton Shirt")
    make_product(client, admin_headers, "W-2", name="Plain Shirt")

    response = client.get(f"{PRODUCTS_URL}?search=100%25", headers=admin_headers).json()
    assert [item["sku"] for item in response["items"]] == ["W-1"]


def test_list_products_filter_by_category(
    client: TestClient, admin_headers: dict
) -> None:
    electronics = make_category(client, admin_headers, "Electronics")
    office = make_category(client, admin_headers, "Office")
    make_product(client, admin_headers, "EL-1", name="Mouse", category_id=electronics)
    make_product(client, admin_headers, "OF-1", name="Pen", category_id=office)
    make_product(client, admin_headers, "NONE-1", name="Loose Item")

    filtered = client.get(
        f"{PRODUCTS_URL}?category_id={electronics}", headers=admin_headers
    ).json()
    assert filtered["total"] == 1
    assert [item["sku"] for item in filtered["items"]] == ["EL-1"]

    combined = client.get(
        f"{PRODUCTS_URL}?category_id={office}&search=pen", headers=admin_headers
    ).json()
    assert combined["total"] == 1
    assert [item["sku"] for item in combined["items"]] == ["OF-1"]

    missing_filter = client.get(
        f"{PRODUCTS_URL}?category_id=999999", headers=admin_headers
    ).json()
    assert missing_filter["total"] == 0


# --- Read one ---


def test_get_product_detail_and_missing(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    created = make_product(client, admin_headers, "READ-1", name="Readable")

    assert client.get(f"{PRODUCTS_URL}/{created['id']}").status_code == 401

    response = client.get(f"{PRODUCTS_URL}/{created['id']}", headers=staff_headers)
    assert response.status_code == 200
    assert response.json()["sku"] == "READ-1"

    missing = client.get(f"{PRODUCTS_URL}/999999", headers=staff_headers)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Product not found."


# --- Update ---


def test_admin_can_update_product(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    old_category = make_category(client, admin_headers, "Old")
    new_category = make_category(client, admin_headers, "New")
    supplier = make_supplier(db_session)
    created = make_product(
        client, admin_headers, "UPD-1", category_id=old_category
    )

    response = client.put(
        f"{PRODUCTS_URL}/{created['id']}",
        json={
            "name": "Updated Name",
            "sku": "upd-2",
            "description": "  New description  ",
            "category_id": new_category,
            "supplier_id": supplier.id,
            "unit_price": "99.50",
            "reorder_level": 12,
        },
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created["id"]
    assert body["name"] == "Updated Name"
    assert body["sku"] == "UPD-2"
    assert body["description"] == "New description"
    assert body["category_id"] == new_category
    assert body["supplier_id"] == supplier.id
    assert as_decimal(body["unit_price"]) == Decimal("99.50")
    assert body["reorder_level"] == 12
    assert body["quantity_on_hand"] == 0


def test_update_product_can_clear_category_and_description(
    client: TestClient, admin_headers: dict
) -> None:
    category_id = make_category(client, admin_headers)
    created = make_product(client, admin_headers, "CLR-1", category_id=category_id)

    response = client.put(
        f"{PRODUCTS_URL}/{created['id']}",
        json={
            "name": "Cleared",
            "sku": "CLR-1",
            "description": None,
            "category_id": None,
            "supplier_id": None,
            "unit_price": "0.00",
            "reorder_level": 0,
        },
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["description"] is None
    assert body["category_id"] is None
    assert body["supplier_id"] is None


def test_update_product_cannot_change_quantity_on_hand(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    created = make_product(client, admin_headers, "QTY-1")

    # Simulate stock that came from a stock operation.
    product = db_session.get(Product, created["id"])
    product.quantity_on_hand = 7
    db_session.commit()

    # A request that tries to set quantity_on_hand is rejected.
    attempt = client.put(
        f"{PRODUCTS_URL}/{created['id']}",
        json={
            "name": "Hacked",
            "sku": "QTY-1",
            "unit_price": "1.00",
            "reorder_level": 1,
            "quantity_on_hand": 999,
        },
        headers=admin_headers,
    )
    assert attempt.status_code == 422

    # A normal update keeps the stored quantity.
    normal = client.put(
        f"{PRODUCTS_URL}/{created['id']}",
        json={
            "name": "Renamed",
            "sku": "QTY-1",
            "unit_price": "2.00",
            "reorder_level": 3,
        },
        headers=admin_headers,
    )
    assert normal.status_code == 200
    assert normal.json()["quantity_on_hand"] == 7

    db_session.refresh(product)
    assert product.quantity_on_hand == 7
    assert product.name == "Renamed"


def test_update_product_errors(
    client: TestClient,
    admin_headers: dict,
    staff_headers: dict,
    db_session: Session,
) -> None:
    first = make_product(client, admin_headers, "ERR-1", name="First")
    second = make_product(client, admin_headers, "ERR-2", name="Second")
    good = {
        "name": "Valid",
        "sku": "ERR-1",
        "unit_price": "5.00",
        "reorder_level": 1,
    }

    no_token = client.put(f"{PRODUCTS_URL}/{first['id']}", json=good)
    assert no_token.status_code == 401

    staff = client.put(
        f"{PRODUCTS_URL}/{first['id']}", json=good, headers=staff_headers
    )
    assert staff.status_code == 403

    missing = client.put(
        f"{PRODUCTS_URL}/999999", json=good, headers=admin_headers
    )
    assert missing.status_code == 404

    # Duplicate SKU of another product (exact, different case, and whitespace).
    duplicate = client.put(
        f"{PRODUCTS_URL}/{second['id']}", json=good, headers=admin_headers
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "A product with this SKU already exists."

    duplicate_case = client.put(
        f"{PRODUCTS_URL}/{second['id']}",
        json={**good, "sku": "  err-1  "},
        headers=admin_headers,
    )
    assert duplicate_case.status_code == 409
    assert duplicate_case.json()["detail"] == "A product with this SKU already exists."

    # Keeping its own SKU (including different case/whitespace) is fine.
    own_sku = client.put(
        f"{PRODUCTS_URL}/{first['id']}", json=good, headers=admin_headers
    )
    assert own_sku.status_code == 200

    own_sku_normalized = client.put(
        f"{PRODUCTS_URL}/{first['id']}",
        json={**good, "sku": "  err-1  "},
        headers=admin_headers,
    )
    assert own_sku_normalized.status_code == 200
    assert own_sku_normalized.json()["sku"] == "ERR-1"

    supplier = make_supplier(db_session)

    bad_values = [
        {**good, "name": " "},
        {**good, "unit_price": "-1.00"},
        {**good, "reorder_level": -5},
        {**good, "category_id": 999999},
        {**good, "supplier_id": 999999},
        {**good, "quantity_on_hand": 10},
    ]
    for payload in bad_values:
        response = client.put(
            f"{PRODUCTS_URL}/{first['id']}", json=payload, headers=admin_headers
        )
        assert response.status_code == 422, payload

    # Missing required fields on PUT are rejected.
    incomplete = client.put(
        f"{PRODUCTS_URL}/{first['id']}",
        json={"name": "No Price", "sku": "ERR-1"},
        headers=admin_headers,
    )
    assert incomplete.status_code == 422

    # Existing valid supplier still accepted.
    with_supplier = client.put(
        f"{PRODUCTS_URL}/{first['id']}",
        json={**good, "name": "Valid", "supplier_id": supplier.id},
        headers=admin_headers,
    )
    assert with_supplier.status_code == 200


# --- Delete ---


def test_admin_can_delete_product_without_movements(
    client: TestClient, admin_headers: dict, db_session: Session
) -> None:
    created = make_product(client, admin_headers, "DEL-1")

    response = client.delete(
        f"{PRODUCTS_URL}/{created['id']}", headers=admin_headers
    )
    assert response.status_code == 204

    assert (
        client.get(f"{PRODUCTS_URL}/{created['id']}", headers=admin_headers).status_code
        == 404
    )
    assert db_session.get(Product, created["id"]) is None


def test_delete_product_errors_and_role_checks(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    created = make_product(client, admin_headers, "DEL-2")
    product_id = created["id"]

    assert client.delete(f"{PRODUCTS_URL}/{product_id}").status_code == 401
    assert (
        client.delete(f"{PRODUCTS_URL}/{product_id}", headers=staff_headers).status_code
        == 403
    )
    assert (
        client.delete(f"{PRODUCTS_URL}/999999", headers=admin_headers).status_code
        == 404
    )

    # Failed attempts did not delete the product.
    assert (
        client.get(f"{PRODUCTS_URL}/{product_id}", headers=admin_headers).status_code
        == 200
    )


def test_delete_product_with_stock_movements_blocked(
    client: TestClient,
    admin_headers: dict,
    admin_user: User,
    db_session: Session,
) -> None:
    created = make_product(client, admin_headers, "MOV-1")
    movement = StockMovement(
        product_id=created["id"],
        movement_type=MovementType.STOCK_IN,
        quantity=5,
        note="Starting stock",
        created_by=admin_user.id,
    )
    db_session.add(movement)
    db_session.commit()

    response = client.delete(
        f"{PRODUCTS_URL}/{created['id']}", headers=admin_headers
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Product has stock movements and cannot be deleted."

    # Product and movement history are still present.
    still_there = client.get(
        f"{PRODUCTS_URL}/{created['id']}", headers=admin_headers
    )
    assert still_there.status_code == 200

    movement_count = db_session.scalar(
        select(func.count())
        .select_from(StockMovement)
        .where(StockMovement.product_id == created["id"])
    )
    assert movement_count == 1
