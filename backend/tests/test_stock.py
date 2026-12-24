import threading
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import delete, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.product import Product
from app.models.stock_movement import MovementType, StockMovement
from app.models.user import User, UserRole
from app.schemas.stock import StockInRequest, StockOutRequest
from app.services import stock_service

PRODUCTS_URL = "/api/v1/products"
STOCK_URL = "/api/v1/stock"
MOVEMENTS_URL = "/api/v1/stock/movements"
LOW_STOCK_URL = "/api/v1/stock/low-stock"


def product_payload(sku: str, name: str = "Stock Product", reorder_level: int = 0) -> dict:
    return {
        "name": name,
        "sku": sku,
        "unit_price": "5.00",
        "reorder_level": reorder_level,
    }


def make_product(
    client: TestClient,
    headers: dict,
    sku: str = "STK-1",
    *,
    name: str = "Stock Product",
    reorder_level: int = 0,
) -> int:
    response = client.post(
        PRODUCTS_URL,
        json=product_payload(sku, name=name, reorder_level=reorder_level),
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


def do_stock_in(
    client: TestClient,
    headers: dict,
    product_id: int,
    quantity: int = 10,
    **extra,
):
    return client.post(
        f"{STOCK_URL}/in",
        json={"product_id": product_id, "quantity": quantity, **extra},
        headers=headers,
    )


def do_stock_out(
    client: TestClient,
    headers: dict,
    product_id: int,
    quantity: int = 1,
    **extra,
):
    return client.post(
        f"{STOCK_URL}/out",
        json={"product_id": product_id, "quantity": quantity, **extra},
        headers=headers,
    )


def product_quantity(client: TestClient, headers: dict, product_id: int) -> int:
    response = client.get(f"{PRODUCTS_URL}/{product_id}", headers=headers)
    assert response.status_code == 200
    return response.json()["quantity_on_hand"]


def movement_count(db_session: Session, product_id: int) -> int:
    return (
        db_session.scalar(
            select(func.count())
            .select_from(StockMovement)
            .where(StockMovement.product_id == product_id)
        )
        or 0
    )


# --- Stock in ---


def test_stock_in_updates_product_and_creates_movement(
    client: TestClient,
    admin_headers: dict,
    admin_user: User,
    db_session: Session,
) -> None:
    product_id = make_product(client, admin_headers, "IN-1", name="Inbound Item")

    response = do_stock_in(
        client,
        admin_headers,
        product_id,
        10,
        reference_number="  PO-123  ",
        notes="  First delivery  ",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["product_id"] == product_id
    assert body["product"] == {
        "id": product_id,
        "name": "Inbound Item",
        "sku": "IN-1",
    }
    assert body["movement_type"] == "STOCK_IN"
    assert body["quantity"] == 10
    assert body["reference_number"] == "PO-123"
    assert body["notes"] == "First delivery"
    assert body["created_by"] == admin_user.id
    assert body["created_by_user"] == {
        "id": admin_user.id,
        "full_name": "Test Admin",
    }
    assert "email" not in body["created_by_user"]
    assert "hashed_password" not in body["created_by_user"]
    assert body["created_at"] is not None

    assert product_quantity(client, admin_headers, product_id) == 10
    assert movement_count(db_session, product_id) == 1

    stored = db_session.scalar(
        select(StockMovement).where(StockMovement.product_id == product_id)
    )
    assert stored is not None
    assert stored.movement_type is MovementType.STOCK_IN
    assert stored.quantity == 10
    assert stored.reference_number == "PO-123"
    assert stored.note == "First delivery"
    assert stored.created_by == admin_user.id


def test_stock_in_optional_fields_can_be_null(
    client: TestClient, admin_headers: dict
) -> None:
    product_id = make_product(client, admin_headers, "IN-2")

    response = do_stock_in(
        client, admin_headers, product_id, 3, reference_number="  ", notes=""
    )
    assert response.status_code == 201
    body = response.json()
    assert body["reference_number"] is None
    assert body["notes"] is None


# --- Stock out ---


def test_stock_out_decreases_quantity_and_creates_movement(
    client: TestClient,
    admin_headers: dict,
    admin_user: User,
    db_session: Session,
) -> None:
    product_id = make_product(client, admin_headers, "OUT-1")
    assert do_stock_in(client, admin_headers, product_id, 10).status_code == 201

    response = do_stock_out(
        client,
        admin_headers,
        product_id,
        4,
        reference_number="SO-9",
        notes="Customer order",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["movement_type"] == "STOCK_OUT"
    assert body["quantity"] == 4
    assert body["reference_number"] == "SO-9"
    assert body["notes"] == "Customer order"
    assert body["created_by"] == admin_user.id
    assert body["created_by_user"] == {
        "id": admin_user.id,
        "full_name": "Test Admin",
    }
    assert "email" not in body["created_by_user"]
    assert body["product"]["sku"] == "OUT-1"

    assert product_quantity(client, admin_headers, product_id) == 6
    assert movement_count(db_session, product_id) == 2


def test_stock_out_can_remove_all_available_stock(
    client: TestClient, admin_headers: dict
) -> None:
    product_id = make_product(client, admin_headers, "OUT-ALL")
    assert do_stock_in(client, admin_headers, product_id, 6).status_code == 201

    response = do_stock_out(client, admin_headers, product_id, 6)
    assert response.status_code == 201
    assert product_quantity(client, admin_headers, product_id) == 0

    too_much = do_stock_out(client, admin_headers, product_id, 1)
    assert too_much.status_code == 409
    assert too_much.json()["detail"] == "Insufficient stock for this product."
    assert product_quantity(client, admin_headers, product_id) == 0


def test_stock_out_rejects_insufficient_stock(
    client: TestClient,
    admin_headers: dict,
    admin_user: User,
    db_session: Session,
) -> None:
    product_id = make_product(client, admin_headers, "SHORT-1")

    # Zero stock.
    zero = do_stock_out(client, admin_headers, product_id, 1)
    assert zero.status_code == 409
    assert zero.json()["detail"] == "Insufficient stock for this product."
    assert product_quantity(client, admin_headers, product_id) == 0
    assert movement_count(db_session, product_id) == 0

    assert do_stock_in(client, admin_headers, product_id, 3).status_code == 201

    response = do_stock_out(client, admin_headers, product_id, 4)
    assert response.status_code == 409
    assert response.json()["detail"] == "Insufficient stock for this product."

    # Quantity and history are unchanged by the rejected request.
    assert product_quantity(client, admin_headers, product_id) == 3
    assert movement_count(db_session, product_id) == 1
    stored_movements = list(
        db_session.scalars(
            select(StockMovement).where(StockMovement.product_id == product_id)
        )
    )
    assert [m.movement_type for m in stored_movements] == [MovementType.STOCK_IN]


# --- Invalid product and input ---


def test_stock_operations_reject_missing_product(
    client: TestClient, admin_headers: dict
) -> None:
    for response in (
        do_stock_in(client, admin_headers, 999999, 1),
        do_stock_out(client, admin_headers, 999999, 1),
    ):
        assert response.status_code == 404
        assert response.json()["detail"] == "Product not found."


def test_stock_operations_validate_input(
    client: TestClient, admin_headers: dict
) -> None:
    product_id = make_product(client, admin_headers, "VALID-1")

    bad_payloads = [
        {"product_id": product_id, "quantity": 0},
        {"product_id": product_id, "quantity": -1},
        {"product_id": product_id, "quantity": 1.5},
        {"product_id": product_id, "quantity": "abc"},
        {"product_id": product_id},
        {"product_id": 0, "quantity": 1},
        {"product_id": -5, "quantity": 1},
        {"product_id": product_id, "quantity": 1, "quantity_on_hand": 10},
        {"product_id": product_id, "quantity": 1, "reference_number": "x" * 101},
        {"product_id": product_id, "quantity": 1, "notes": "x" * 2001},
    ]
    for url in (f"{STOCK_URL}/in", f"{STOCK_URL}/out"):
        for payload in bad_payloads:
            response = client.post(url, json=payload, headers=admin_headers)
            assert response.status_code == 422, (url, payload)

    # Nothing was recorded by the rejected requests.
    assert product_quantity(client, admin_headers, product_id) == 0


# --- Authorization ---


def test_stock_operations_require_admin(
    client: TestClient, admin_headers: dict, staff_headers: dict
) -> None:
    product_id = make_product(client, admin_headers, "ROLE-1")
    payload = {"product_id": product_id, "quantity": 5}

    for url in (f"{STOCK_URL}/in", f"{STOCK_URL}/out"):
        no_token = client.post(url, json=payload)
        assert no_token.status_code == 401

        staff = client.post(url, json=payload, headers=staff_headers)
        assert staff.status_code == 403
        assert staff.json()["detail"] == "Admin access is required."

    assert product_quantity(client, admin_headers, product_id) == 0


# --- Transaction rollback ---


def test_stock_in_rolls_back_when_movement_insert_fails(
    client: TestClient,
    admin_headers: dict,
    admin_user: User,
    db_session: Session,
) -> None:
    product_id = make_product(client, admin_headers, "ROLLBACK-IN")

    def fail_movement_insert(session, flush_context, instances):
        if any(isinstance(obj, StockMovement) for obj in session.new):
            raise IntegrityError(
                "INSERT INTO stock_movements", {}, Exception("forced failure")
            )

    event.listen(db_session, "before_flush", fail_movement_insert)
    try:
        response = do_stock_in(client, admin_headers, product_id, 5)
    finally:
        event.remove(db_session, "before_flush", fail_movement_insert)

    assert response.status_code == 500
    assert response.json()["detail"] == "Stock operation failed."
    assert product_quantity(client, admin_headers, product_id) == 0
    assert movement_count(db_session, product_id) == 0


def test_stock_out_rolls_back_when_movement_insert_fails(
    client: TestClient,
    admin_headers: dict,
    admin_user: User,
    db_session: Session,
) -> None:
    product_id = make_product(client, admin_headers, "ROLLBACK-OUT")
    assert do_stock_in(client, admin_headers, product_id, 10).status_code == 201

    def fail_movement_insert(session, flush_context, instances):
        if any(isinstance(obj, StockMovement) for obj in session.new):
            raise IntegrityError(
                "INSERT INTO stock_movements", {}, Exception("forced failure")
            )

    event.listen(db_session, "before_flush", fail_movement_insert)
    try:
        response = do_stock_out(client, admin_headers, product_id, 3)
    finally:
        event.remove(db_session, "before_flush", fail_movement_insert)

    assert response.status_code == 500
    assert response.json()["detail"] == "Stock operation failed."
    assert product_quantity(client, admin_headers, product_id) == 10
    assert movement_count(db_session, product_id) == 1


# --- Movement history ---


def test_list_movements_requires_login_allows_staff_and_sorts_newest_first(
    client: TestClient,
    admin_headers: dict,
    staff_headers: dict,
    admin_user: User,
) -> None:
    product_id = make_product(client, admin_headers, "HIST-1")

    assert (
        do_stock_in(
            client, admin_headers, product_id, 5, reference_number="REF-IN"
        ).status_code
        == 201
    )
    assert (
        do_stock_out(
            client, admin_headers, product_id, 2, notes="Used"
        ).status_code
        == 201
    )

    assert client.get(MOVEMENTS_URL).status_code == 401

    response = client.get(MOVEMENTS_URL, headers=staff_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["pages"] == 1
    assert [item["movement_type"] for item in body["items"]] == [
        "STOCK_OUT",
        "STOCK_IN",
    ]
    first = body["items"][0]
    assert first["product"] == {
        "id": product_id,
        "name": "Stock Product",
        "sku": "HIST-1",
    }
    assert first["quantity"] == 2
    assert first["notes"] == "Used"
    assert first["reference_number"] is None
    assert first["created_by"] == admin_user.id
    assert first["created_by_user"] == {
        "id": admin_user.id,
        "full_name": "Test Admin",
    }
    assert "email" not in first["created_by_user"]
    assert "hashed_password" not in first["created_by_user"]
    assert first["created_at"] is not None
    assert body["items"][1]["reference_number"] == "REF-IN"


def test_list_movements_pagination_and_bad_pagination(
    client: TestClient, admin_headers: dict
) -> None:
    product_id = make_product(client, admin_headers, "PAGE-1")
    for _ in range(3):
        assert do_stock_in(client, admin_headers, product_id, 1).status_code == 201

    page1 = client.get(
        f"{MOVEMENTS_URL}?page=1&page_size=2", headers=admin_headers
    ).json()
    assert page1["total"] == 3
    assert page1["pages"] == 2
    assert page1["page"] == 1
    assert page1["page_size"] == 2
    assert len(page1["items"]) == 2

    page2 = client.get(
        f"{MOVEMENTS_URL}?page=2&page_size=2", headers=admin_headers
    ).json()
    assert page2["page"] == 2
    assert len(page2["items"]) == 1

    beyond = client.get(
        f"{MOVEMENTS_URL}?page=3&page_size=2", headers=admin_headers
    ).json()
    assert beyond["total"] == 3
    assert beyond["pages"] == 2
    assert beyond["page"] == 3
    assert beyond["items"] == []

    huge_page = client.get(
        f"{MOVEMENTS_URL}?page=100000000000000000000&page_size=2",
        headers=admin_headers,
    )
    assert huge_page.status_code == 200
    assert huge_page.json()["total"] == 3
    assert huge_page.json()["pages"] == 2
    assert huge_page.json()["items"] == []

    assert (
        client.get(f"{MOVEMENTS_URL}?page=0", headers=admin_headers).status_code == 422
    )
    assert (
        client.get(f"{MOVEMENTS_URL}?page=-1", headers=admin_headers).status_code == 422
    )
    assert (
        client.get(f"{MOVEMENTS_URL}?page=abc", headers=admin_headers).status_code
        == 422
    )
    assert (
        client.get(f"{MOVEMENTS_URL}?page_size=0", headers=admin_headers).status_code
        == 422
    )
    assert (
        client.get(
            f"{MOVEMENTS_URL}?page_size=101", headers=admin_headers
        ).status_code
        == 422
    )


def test_list_movements_filters_by_product_type_and_date(
    client: TestClient,
    admin_headers: dict,
    staff_headers: dict,
    db_session: Session,
) -> None:
    product_a = make_product(client, admin_headers, "FILTER-A", name="Product A")
    product_b = make_product(client, admin_headers, "FILTER-B", name="Product B")

    assert do_stock_in(client, admin_headers, product_a, 5).status_code == 201
    assert do_stock_out(client, admin_headers, product_a, 2).status_code == 201
    assert do_stock_in(client, admin_headers, product_b, 7).status_code == 201

    # Give the movements known timestamps so date filters are deterministic.
    base = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
    stored = list(
        db_session.scalars(
            select(StockMovement)
            .where(StockMovement.product_id.in_([product_a, product_b]))
            .order_by(StockMovement.id)
        )
    )
    assert len(stored) == 3
    for offset, movement in enumerate(stored):
        movement.created_at = base + timedelta(days=offset)
    db_session.commit()

    def get(params: dict) -> dict:
        response = client.get(MOVEMENTS_URL, params=params, headers=staff_headers)
        assert response.status_code == 200, response.json()
        return response.json()

    by_product = get({"product_id": product_a})
    assert by_product["total"] == 2
    assert {item["product_id"] for item in by_product["items"]} == {product_a}

    by_type = get({"movement_type": "STOCK_OUT"})
    assert by_type["total"] == 1
    assert by_type["items"][0]["movement_type"] == "STOCK_OUT"

    combined = get({"product_id": product_a, "movement_type": "STOCK_IN"})
    assert combined["total"] == 1
    assert combined["items"][0]["quantity"] == 5

    only_middle = get(
        {
            "start_date": (base + timedelta(days=1)).isoformat(),
            "end_date": (base + timedelta(days=1)).isoformat(),
        }
    )
    assert only_middle["total"] == 1
    assert only_middle["items"][0]["product_id"] == product_a
    assert only_middle["items"][0]["movement_type"] == "STOCK_OUT"

    from_day_two = get({"start_date": (base + timedelta(days=2)).isoformat()})
    assert from_day_two["total"] == 1
    assert from_day_two["items"][0]["product_id"] == product_b

    unknown_product = get({"product_id": 999999})
    assert unknown_product["total"] == 0
    assert unknown_product["items"] == []

    invalid_type = client.get(
        f"{MOVEMENTS_URL}?movement_type=BAD", headers=staff_headers
    )
    assert invalid_type.status_code == 422

    invalid_product = client.get(
        f"{MOVEMENTS_URL}?product_id=0", headers=staff_headers
    )
    assert invalid_product.status_code == 422

    bad_range = client.get(
        MOVEMENTS_URL,
        params={
            "start_date": (base + timedelta(days=2)).isoformat(),
            "end_date": base.isoformat(),
        },
        headers=staff_headers,
    )
    assert bad_range.status_code == 422
    assert bad_range.json()["detail"] == "start_date must not be after end_date."


def test_get_movement_detail_and_missing(
    client: TestClient,
    admin_headers: dict,
    staff_headers: dict,
    admin_user: User,
) -> None:
    product_id = make_product(client, admin_headers, "DETAIL-1")
    created = do_stock_in(
        client,
        admin_headers,
        product_id,
        5,
        reference_number="DET-1",
        notes="Detail note",
    )
    movement_id = created.json()["id"]

    assert client.get(f"{MOVEMENTS_URL}/{movement_id}").status_code == 401

    response = client.get(f"{MOVEMENTS_URL}/{movement_id}", headers=staff_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == movement_id
    assert body["product_id"] == product_id
    assert body["product"]["sku"] == "DETAIL-1"
    assert body["movement_type"] == "STOCK_IN"
    assert body["quantity"] == 5
    assert body["reference_number"] == "DET-1"
    assert body["notes"] == "Detail note"
    assert body["created_by"] == admin_user.id
    assert body["created_by_user"] == {
        "id": admin_user.id,
        "full_name": "Test Admin",
    }
    assert "email" not in body["created_by_user"]
    assert body["created_at"] is not None

    missing = client.get(f"{MOVEMENTS_URL}/999999", headers=staff_headers)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Stock movement not found."


def test_movements_are_immutable_through_the_api(
    client: TestClient,
    admin_headers: dict,
    staff_headers: dict,
    db_session: Session,
) -> None:
    product_id = make_product(client, admin_headers, "IMM-1")
    created = do_stock_in(
        client, admin_headers, product_id, 5, reference_number="FIXED"
    )
    movement_id = created.json()["id"]
    payload = {"product_id": product_id, "quantity": 99, "notes": "changed"}

    for method, url in (
        ("PUT", f"{MOVEMENTS_URL}/{movement_id}"),
        ("PATCH", f"{MOVEMENTS_URL}/{movement_id}"),
        ("POST", MOVEMENTS_URL),
    ):
        response = client.request(method, url, json=payload, headers=admin_headers)
        assert response.status_code == 405, (method, url)

    delete_response = client.delete(
        f"{MOVEMENTS_URL}/{movement_id}", headers=admin_headers
    )
    assert delete_response.status_code == 405

    # Staff cannot change movements either.
    staff_delete = client.delete(
        f"{MOVEMENTS_URL}/{movement_id}", headers=staff_headers
    )
    assert staff_delete.status_code == 405

    stored = db_session.get(StockMovement, movement_id)
    assert stored is not None
    assert stored.quantity == 5
    assert stored.reference_number == "FIXED"
    assert stored.note is None
    assert product_quantity(client, admin_headers, product_id) == 5


# --- Low stock ---


def test_low_stock_boundary_filtering_and_roles(
    client: TestClient,
    admin_headers: dict,
    staff_headers: dict,
    db_session: Session,
) -> None:
    low_id = make_product(
        client, admin_headers, "LOW-1", name="A Low", reorder_level=5
    )
    equal_id = make_product(
        client, admin_headers, "LOW-2", name="B Equal", reorder_level=5
    )
    ok_id = make_product(
        client, admin_headers, "LOW-3", name="C OK", reorder_level=5
    )
    zero_id = make_product(
        client, admin_headers, "LOW-4", name="D Zero", reorder_level=0
    )
    stocked_zero_level = make_product(
        client, admin_headers, "LOW-5", name="E Stocked", reorder_level=0
    )

    assert do_stock_in(client, admin_headers, low_id, 2).status_code == 201
    assert do_stock_in(client, admin_headers, equal_id, 5).status_code == 201
    assert do_stock_in(client, admin_headers, ok_id, 6).status_code == 201
    # zero_id stays at 0 with reorder_level 0 (boundary included).
    assert do_stock_in(client, admin_headers, stocked_zero_level, 1).status_code == 201

    assert client.get(LOW_STOCK_URL).status_code == 401

    response = client.get(LOW_STOCK_URL, headers=staff_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["pages"] == 1
    assert [item["sku"] for item in body["items"]] == ["LOW-1", "LOW-2", "LOW-4"]

    low_item = body["items"][0]
    assert set(low_item) == {
        "id",
        "name",
        "sku",
        "quantity_on_hand",
        "reorder_level",
    }
    assert low_item == {
        "id": low_id,
        "name": "A Low",
        "sku": "LOW-1",
        "quantity_on_hand": 2,
        "reorder_level": 5,
    }
    assert body["items"][1] == {
        "id": equal_id,
        "name": "B Equal",
        "sku": "LOW-2",
        "quantity_on_hand": 5,
        "reorder_level": 5,
    }
    assert body["items"][2]["quantity_on_hand"] == 0
    assert body["items"][2]["reorder_level"] == 0
    assert stocked_zero_level not in {
        item["id"] for item in body["items"]
    }
    assert ok_id not in {item["id"] for item in body["items"]}

    # Reading low stock does not change stock.
    for product_id, expected in ((low_id, 2), (equal_id, 5), (ok_id, 6)):
        assert product_quantity(client, admin_headers, product_id) == expected
        assert db_session.get(Product, product_id).quantity_on_hand == expected

    page1 = client.get(
        f"{LOW_STOCK_URL}?page=1&page_size=2", headers=staff_headers
    ).json()
    assert page1["total"] == 3
    assert page1["pages"] == 2
    assert len(page1["items"]) == 2

    page2 = client.get(
        f"{LOW_STOCK_URL}?page=2&page_size=2", headers=staff_headers
    ).json()
    assert page2["page"] == 2
    assert len(page2["items"]) == 1
    assert page2["items"][0]["sku"] == "LOW-4"

    assert (
        client.get(f"{LOW_STOCK_URL}?page=0", headers=staff_headers).status_code == 422
    )
    assert (
        client.get(f"{LOW_STOCK_URL}?page_size=101", headers=staff_headers).status_code
        == 422
    )


# --- Concurrent stock out ---


def test_concurrent_stock_out_cannot_make_stock_negative() -> None:
    """Two stock-out requests for the last units run at the same time.

    This test uses committed temporary rows so two database sessions can see
    them. All rows are deleted in the finally block.
    """
    suffix = uuid.uuid4().hex[:12]
    admin_id: int | None = None
    product_id: int | None = None
    try:
        with SessionLocal() as seed:
            admin = User(
                full_name="Concurrency Admin",
                email=f"concurrency-{suffix}@example.com",
                hashed_password=hash_password("Stockwise123"),
                role=UserRole.ADMIN,
            )
            seed.add(admin)
            seed.flush()
            admin_id = admin.id

            product = Product(
                name="Concurrency Product",
                sku=f"CONC-{suffix}",
                unit_price=Decimal("1.00"),
                quantity_on_hand=0,
                reorder_level=0,
            )
            seed.add(product)
            seed.flush()
            product_id = product.id
            seed.commit()

            stock_service.stock_in(
                seed,
                StockInRequest(product_id=product_id, quantity=5),
                user_id=admin_id,
            )

        barrier = threading.Barrier(2)
        results: list[str | int] = []
        results_lock = threading.Lock()

        def worker() -> None:
            session = SessionLocal()
            try:
                barrier.wait(timeout=5)
                try:
                    stock_service.stock_out(
                        session,
                        StockOutRequest(product_id=product_id, quantity=4),
                        user_id=admin_id,
                    )
                    outcome: str | int = "ok"
                except HTTPException as exc:
                    session.rollback()
                    outcome = exc.status_code
                with results_lock:
                    results.append(outcome)
            finally:
                session.close()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)
            assert not thread.is_alive(), "Stock-out thread did not finish."

        assert sorted(map(str, results)) == ["409", "ok"]

        with SessionLocal() as check:
            stored_product = check.get(Product, product_id)
            assert stored_product is not None
            assert stored_product.quantity_on_hand == 1
            movements = list(
                check.scalars(
                    select(StockMovement).where(
                        StockMovement.product_id == product_id
                    )
                )
            )
            assert sorted(m.movement_type.value for m in movements) == [
                "STOCK_IN",
                "STOCK_OUT",
            ]
            assert [m.quantity for m in movements if m.movement_type is MovementType.STOCK_OUT] == [4]
    finally:
        if admin_id is not None:
            with SessionLocal() as cleanup:
                if product_id is not None:
                    cleanup.execute(
                        delete(StockMovement).where(
                            StockMovement.product_id == product_id
                        )
                    )
                    cleanup.execute(delete(Product).where(Product.id == product_id))
                cleanup.execute(delete(User).where(User.id == admin_id))
                cleanup.commit()
